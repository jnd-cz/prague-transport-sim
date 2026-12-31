# SPDX-License-Identifier: AGPL-3.0-or-later
"""Player feedback (#350): python -I tools/feedback.py [--site NAME] [--kind K] [--line N] [--all] [--open] [--perf]

    python -I tools/feedback.py --sync                   # the data store's notes here, this machine's there; and GitHub's citations
    python -I tools/feedback.py mark ID seen             # (#911) a note's state, written as an event of its own
    python -I tools/feedback.py mark ID dismissed "why"  # (the reason is required)
    python -I tools/feedback.py mark ID resolved --version alpha-5   # looked at again in that version
    python -I tools/feedback.py mark ID dup fb-…         # the same report as that note: it follows that note's state

Lists the notes in <feedback>/<site>/ (pulled from a host by tools/deploy.py --pull, or written by tools/serve.py
as site "local"; <feedback> is beside the data cache, _dest()), newest first, grouped by kind, each with its state.
A note becomes an issue when someone decides so. --all also lists the resolved, dismissed and duplicate notes; --open
is the work list: every report not resolved, dismissed or a duplicate, oldest first.
--perf: how the game runs per machine, from the shifts' summaries (kind perf) and the performance tests
(perftest): a row per machine, browser, kind and game version, with that row's run count and the latest run's
frames per second, shares of frames over 20 and 33 ms and GPU time (one run's figures, never mixed); then which
machines and browsers could draw with WebGPU (#1539).
save() is the one writer of a note: the screenshot goes beside it as <id>.jpg.

States (#911): new (nothing yet), seen, filed (an issue or PR cites the note's id), fixed (every issue citing it closed
as completed; with only PRs citing it, every one merged), resolved, dismissed, duplicate. The last four and seen are
events: <id>.<UTC time>-<machine>.event.json, written once beside the note, the latest one counts (a seen after a
dismissal opens the note again); filed and fixed come from GitHub (citations.json, refreshed by --sync) and stand
above new and seen only. A run's numbers (kind perf, perftest) without a written note are no report and have no state.
An <id>.done of before #911 is read as seen, and --sync turns it into a seen event.

The store (#911): store/feedback/<site>/ holds every machine's notes, screenshots and events. Each is written once
under a name of its own, so --sync copies only what one side lacks, both ways, and deletes nothing. deploy.py --pull
syncs after it pulled. Package submissions stay off the store (they hold the author's contact).
"""
import argparse
import base64
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _dest():
    """Where the notes live: $TRAM_FEEDBACK, else beside the machine's data cache ($TRAMDATA_CACHE/../feedback), so
    every checkout and worktree on the machine reads the same notes and the deploy checkout's pulls reach them;
    else reports/feedback/ of this checkout. Never in git: a tester's note is theirs, not the public repo's."""
    if os.environ.get("TRAM_FEEDBACK"):
        return os.environ["TRAM_FEEDBACK"]
    if os.environ.get("TRAMDATA_CACHE"):
        return os.path.join(os.path.dirname(os.path.abspath(os.environ["TRAMDATA_CACHE"])), "feedback")
    return os.path.join(ROOT, "reports", "feedback")


DEST = _dest()
ID = re.compile(r"fb-\d{8}-\d{6}-[0-9a-f]{8}")
JPEG = "data:image/jpeg;base64,"
# (the caps of tools/feedback.php, which tools/serve.py applies to the notes it takes locally: change both)
MAX_BODY, MAX_NOTE = 2_000_000, 5000


def invalid(rec):
    """What makes a posted note unacceptable (as feedback.php decides), or None."""
    if not isinstance(rec, dict):
        return "json"
    if not isinstance(rec.get("note"), str) or len(rec["note"]) > MAX_NOTE:
        return "note"
    if rec.get("shot") is not None and not (isinstance(rec["shot"], str) and rec["shot"].startswith(JPEG)):
        return "shot"
    return None


def new_id():
    import datetime
    import secrets
    return f"fb-{datetime.datetime.now(datetime.timezone.utc):%Y%m%d-%H%M%S}-{secrets.token_hex(4)}"


def save(site_dir, rec):
    """A note (as feedback.php stores it, with its id) into site_dir: <id>.json and the screenshot as <id>.jpg.
    Returns the note's path, or None for a note without a valid id."""
    nid = rec.get("id") if isinstance(rec, dict) else None
    if not isinstance(nid, str) or not ID.fullmatch(nid):
        return None
    os.makedirs(site_dir, exist_ok=True)
    shot = rec.get("shot")
    if isinstance(shot, str) and shot.startswith(JPEG):
        with open(os.path.join(site_dir, nid + ".jpg"), "wb") as fh:
            fh.write(base64.b64decode(shot[len(JPEG):]))
        rec = {**rec, "shot": nid + ".jpg"}
    path = os.path.join(site_dir, nid + ".json")
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as fh:
        json.dump(rec, fh, ensure_ascii=False, indent=1)
    os.replace(path + ".tmp", path)
    return path


def sites(dest=None):
    """The site folders of dest (alpha, test, local): {site: its path}."""
    dest = dest or DEST
    names = sorted(os.listdir(dest)) if os.path.isdir(dest) else []
    return {s: os.path.join(dest, s) for s in names if SITE.fullmatch(s) and os.path.isdir(os.path.join(dest, s))}


def notes(dest=None, site=None, everything=False):
    """[(site, note)] newest first; without everything, not the resolved, dismissed and duplicate ones."""
    dest, out = dest or DEST, []
    for s, d in sites(dest).items():
        if site and s != site:
            continue
        for f in os.listdir(d):
            if not (f.endswith(".json") and ID.fullmatch(f[:-5])):
                continue
            try:
                with open(os.path.join(d, f), encoding="utf-8") as fh:
                    out.append((s, json.load(fh)))
            except ValueError:
                print(f"{s}/{f}: not JSON, skipped", file=sys.stderr)
    if not everything:
        st = states(out, dest)
        out = [(s, n) for s, n in out if st.get(n.get("id"), ("new",))[0] not in TERMINAL]
    return sorted(out, key=lambda sn: sn[1].get("id", ""), reverse=True)


# ---------------------------------------------------------------- a note's state (#911)
SITE = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
STAMP = re.compile(r"\d{8}-\d{6}")
EVENT = re.compile(r"(fb-\d{8}-\d{6}-[0-9a-f]{8})\.(\d{8}-\d{6})-([a-z0-9-]{1,40})\.event\.json")
MARKS = ("seen", "resolved", "dismissed", "duplicate")
TERMINAL = ("resolved", "dismissed", "duplicate")
DATA_KINDS = ("perf", "perftest")  # (a run's numbers: no report unless the player wrote something with it)
CITATIONS = "citations.json"


def machine_name():
    """This machine's name in its events: $TRAM_MACHINE, else the host name, lower case."""
    n = os.environ.get("TRAM_MACHINE") or socket.gethostname()
    return re.sub(r"[^a-z0-9-]+", "-", n.lower()).strip("-")[:40] or "machine"


def is_report(n):
    return n.get("kind") not in DATA_KINDS or bool((n.get("note") or "").strip())


def find(nid, dest=None):
    """The site folder holding the note nid, or None."""
    for d in sites(dest).values():
        if os.path.exists(os.path.join(d, nid + ".json")):
            return d
    return None


def write_whole(path, obj):
    tmp = path + ".part"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def mark(nid, state, why=None, version=None, of=None, dest=None, by=None, now=None):
    """Write one event for the note nid; returns its path. Raises ValueError on a bad mark."""
    if state == "dup":
        state = "duplicate"
    if state not in MARKS:
        raise ValueError(f"{state}: a mark is one of {', '.join(MARKS)}")
    if not ID.fullmatch(nid or ""):
        raise ValueError(f"{nid}: not a note's id")
    d = find(nid, dest)
    if not d:
        raise ValueError(f"{nid}: no such note here (feedback.py --sync first?)")
    if state == "dismissed" and not (why or "").strip():
        raise ValueError("a dismissal says why")
    if state == "duplicate" and (not ID.fullmatch(of or "") or of == nid):
        raise ValueError("a duplicate names the other note's id")
    by = by or machine_name()
    t = time.gmtime(now if now is not None else time.time())
    stamp = time.strftime("%Y%m%d-%H%M%S", t)
    path = os.path.join(d, f"{nid}.{stamp}-{by}.event.json")
    if os.path.exists(path):  # (a second mark within the second on this machine)
        raise ValueError(f"{os.path.basename(path)} exists: mark again in a second")
    ev = {"id": nid, "state": state, "t": time.strftime("%Y-%m-%dT%H:%M:%SZ", t), "by": by}
    for k, v in (("why", why), ("version", version), ("of", of if state == "duplicate" else None)):
        if v:
            ev[k] = v
    write_whole(path, ev)
    return path


def events(dest=None):
    """{note id: [event, …] oldest first}; an <id>.done of before #911 is a seen event at the file's time."""
    out = {}
    for d in sites(dest).values():
        for f in os.listdir(d):
            m = EVENT.fullmatch(f)
            if m:
                try:
                    with open(os.path.join(d, f), encoding="utf-8") as fh:
                        ev = json.load(fh)
                except ValueError:
                    print(f"{f}: not JSON, skipped", file=sys.stderr)
                    continue
                if isinstance(ev, dict) and ev.get("state") in MARKS:
                    out.setdefault(m.group(1), []).append((m.group(2), m.group(3), ev))
            elif f.endswith(".done") and ID.fullmatch(f[:-5]):
                t = time.strftime("%Y%m%d-%H%M%S", time.gmtime(os.path.getmtime(os.path.join(d, f))))
                out.setdefault(f[:-5], []).append((t, "", {"state": "seen", "why": "marked done before #911"}))
    return {k: [ev for _, _, ev in sorted(v, key=lambda e: (e[0], e[1]))] for k, v in out.items()}


def citations(dest=None):
    """{note id: [{number, pr, state, reason}, …]} from the cached GitHub citations (refresh_citations)."""
    try:
        with open(os.path.join(dest or DEST, CITATIONS), encoding="utf-8") as fh:
            items = json.load(fh).get("items", {})
    except (OSError, ValueError):
        return {}
    out = {}
    for it in items.values():
        for nid in it.get("ids", []):
            out.setdefault(nid, []).append({k: it.get(k) for k in ("number", "pr", "state", "reason")})
    for v in out.values():
        v.sort(key=lambda c: c["number"])
    return out


def state_of(nid, evs, cites, depth=0):
    """(state, detail) of one note: detail is the duplicate's other note, the dismissal's reason, the version a
    resolution was seen in, or the citing issues ('#13 open')."""
    last = (evs.get(nid) or [None])[-1]
    if last and last["state"] == "duplicate":
        return "duplicate", last.get("of")
    if last and last["state"] in ("resolved", "dismissed"):
        return last["state"], last.get("why") or last.get("version") or ""
    cs = cites.get(nid)
    if cs:
        issues = [c for c in cs if not c["pr"]]
        done = all(c["state"] == "CLOSED" and c["reason"] == "COMPLETED" for c in issues) if issues else \
            all(c["state"] == "MERGED" for c in cs)
        said = ", ".join(f"#{c['number']} {(c['state'] or '?').lower()}"
                         + (" (not planned)" if c["reason"] == "NOT_PLANNED" else "") for c in cs)
        return ("fixed" if done else "filed"), said
    return ("seen", "") if last else ("new", "")


def states(got, dest=None):
    """{note id: (state, detail)} of the notes in got ([(site, note)]); a run's numbers are left out."""
    evs, cites = events(dest), citations(dest)
    return {n["id"]: state_of(n["id"], evs, cites) for _, n in got if n.get("id") and is_report(n)}


def counts(dest=None):
    """{state: notes} over every report of this machine (board.py's line)."""
    out = {}
    for st, _ in states(notes(dest, everything=True), dest).values():
        out[st] = out.get(st, 0) + 1
    return out


# ---------------------------------------------------------------- GitHub's citations (#911)
GQL = """query($owner: String!, $name: String!, $cursor: String) { repository(owner: $owner, name: $name) {
  %s(first: 50, after: $cursor, orderBy: {field: UPDATED_AT, direction: DESC}) {
    pageInfo { hasNextPage endCursor }
    nodes { number state %s updatedAt body comments(first: 100) { pageInfo { hasNextPage } nodes { body } } } } } }"""
FB_ANY = re.compile(r"fb-\d{8}-\d{6}-[0-9a-f]{8}")


def gh_json(*a):
    r = subprocess.run(["gh", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip()[:300])
    return json.loads(r.stdout) if r.stdout.strip() else None


def refresh_citations(dest=None, gh=gh_json, out=sys.stdout):
    """citations.json: every issue and PR whose body or comments name a note's id, with its state. Only what GitHub
    changed since the last refresh is read (the newest first, stopping at the last refresh's time)."""
    dest = dest or DEST
    path = os.path.join(dest, CITATIONS)
    try:
        with open(path, encoding="utf-8") as fh:
            have = json.load(fh)
    except (OSError, ValueError):
        have = {}
    since, items = have.get("since") or "", dict(have.get("items") or {})
    newest, read = since, 0
    for kind, reason in (("issues", "stateReason"), ("pullRequests", "")):
        cursor = None
        while True:
            a = ["api", "graphql", "-f", "query=" + GQL % (kind, reason), "-F", "owner={owner}", "-F", "name={repo}"]
            page = gh(*a, *(["-f", f"cursor={cursor}"] if cursor else []))["data"]["repository"][kind]
            stop = False
            for n in page["nodes"]:
                if since and n["updatedAt"] <= since:
                    stop = True
                    break
                read += 1
                newest = max(newest, n["updatedAt"])
                texts = [n.get("body") or ""] + [c.get("body") or "" for c in n["comments"]["nodes"]]
                if n["comments"]["pageInfo"]["hasNextPage"]:  # (over 100 comments: the rest by the REST pages)
                    pages = gh("api", "--paginate", "--slurp", f"repos/{{owner}}/{{repo}}/issues/{n['number']}/comments") or []
                    texts += [c.get("body") or "" for p in pages for c in p]
                ids = sorted(set(FB_ANY.findall("\n".join(texts))))
                key = str(n["number"])
                if ids:
                    items[key] = {"number": n["number"], "pr": kind == "pullRequests", "state": n["state"],
                                  "reason": n.get("stateReason"), "ids": ids}
                else:
                    items.pop(key, None)
            if stop or not page["pageInfo"]["hasNextPage"]:
                break
            cursor = page["pageInfo"]["endCursor"]
    os.makedirs(dest, exist_ok=True)
    write_whole(path, {"since": newest, "items": dict(sorted(items.items(), key=lambda kv: int(kv[0])))})
    print(f"GitHub: {read} issues and PRs read, {len(items)} cite notes", file=out)
    return items


# ---------------------------------------------------------------- the store (#911)
SYNCED = re.compile(r"(fb-\d{8}-\d{6}-[0-9a-f]{8})(\.json|\.jpg|\.\d{8}-\d{6}-[a-z0-9-]{1,40}\.event\.json)")


def _tmp():
    # (sftp gets paths relative to the checkout: a temp folder on another drive has none; as snapshot.py)
    return tempfile.mkdtemp(prefix=".feedback-", dir=ROOT)


class StoreRemote:
    """store/<folder>/<site>/ in the data store, over the system's sftp (snapshot.Store): feedback/ here, timetables/ for
    tools/timetable_archive.py (#1471). `synced`: the names it holds; anything else there is left alone."""

    CHUNK = 200  # (files a session: one of 1117 was reset by the server, snapshot.py)

    def __init__(self, spec=None, folder="feedback", synced=SYNCED):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import snapshot
        self.st = snapshot.Store(spec or os.environ.get("TRAMDATA_STORE", "tramdata:store"))
        self.base, self.synced = f"{self.st.dir}/{folder}", synced
        self.limit = lambda size: snapshot.BASE + size / snapshot.RATE  # (s a session's upload may take: one hung, #1212)

    def listing(self):
        """{site: {file names}}."""
        top = self.st.run([f'-ls -1 "{self.base}"'], check=False)
        found = [ln.strip().rsplit("/", 1)[-1] for ln in top.splitlines() if ln.strip().startswith(self.base + "/")]
        out = {s: set() for s in found if SITE.fullmatch(s)}
        if not out:
            return out
        listed = self.st.run([f'-ls -1 "{self.base}/{s}"' for s in out], check=False)
        for ln in listed.splitlines():
            ln = ln.strip()
            if ln.startswith(self.base + "/"):
                s, _, f = ln[len(self.base) + 1:].partition("/")
                if s in out and self.synced.fullmatch(f):
                    out[s].add(f)
        return out

    def put(self, items):
        """items: [(local path, site, name)]; each under a temporary name, then renamed (no half files)."""
        for i in range(0, len(items), self.CHUNK):
            d = _tmp()
            try:
                cmds = [f'-mkdir "{self.base}"'] + [f'-mkdir "{self.base}/{s}"' for s in sorted({s for _, s, _ in items})]
                for path, s, f in items[i:i + self.CHUNK]:
                    loc = os.path.join(d, f)
                    shutil.copyfile(path, loc)
                    r = os.path.relpath(loc, ROOT).replace("\\", "/")
                    to = f"{self.base}/{s}/{f}"
                    cmds += [f'-rm "{to}.part"', f'put "{r}" "{to}.part"', f'rename "{to}.part" "{to}"']
                self.st.run(cmds, limit=self.limit(sum(os.path.getsize(p) for p, _, _ in items[i:i + self.CHUNK])))
            finally:
                shutil.rmtree(d, ignore_errors=True)

    def get(self, items, into):
        """items: [(site, name)] fetched into the folder into (inside the checkout) as <site>/<name>."""
        for i in range(0, len(items), self.CHUNK):
            cmds = []
            for s, f in items[i:i + self.CHUNK]:
                os.makedirs(os.path.join(into, s), exist_ok=True)
                r = os.path.relpath(os.path.join(into, s, f), ROOT).replace("\\", "/")
                cmds.append(f'-get "{self.base}/{s}/{f}" "{r}"')
            self.st.run(cmds, check=False, watch=into)


class FolderRemote:
    """A folder as the store (the tests; or TRAM_FEEDBACK_STORE=<folder> for a shared drive)."""

    def __init__(self, root, synced=SYNCED):
        self.root, self.synced = root, synced

    def listing(self):
        return {s: {f for f in os.listdir(d) if self.synced.fullmatch(f)} for s, d in sites(self.root).items()}

    def put(self, items):
        for path, s, f in items:
            os.makedirs(os.path.join(self.root, s), exist_ok=True)
            shutil.copyfile(path, os.path.join(self.root, s, f + ".part"))
            os.replace(os.path.join(self.root, s, f + ".part"), os.path.join(self.root, s, f))

    def get(self, items, into):
        for s, f in items:
            os.makedirs(os.path.join(into, s), exist_ok=True)
            shutil.copyfile(os.path.join(self.root, s, f), os.path.join(into, s, f))


def remote():
    return FolderRemote(os.environ["TRAM_FEEDBACK_STORE"]) if os.environ.get("TRAM_FEEDBACK_STORE") else StoreRemote()


def fetched_ok(path, name):
    """Whether a fetched file is whole: a note's JSON with its own id, an event, a JPEG."""
    try:
        if name.endswith(".jpg"):
            with open(path, "rb") as fh:
                return fh.read(2) == b"\xff\xd8"
        with open(path, encoding="utf-8") as fh:
            rec = json.load(fh)
    except (OSError, ValueError):
        return False
    if name.endswith(".event.json"):
        return isinstance(rec, dict) and rec.get("state") in MARKS
    return isinstance(rec, dict) and rec.get("id") == name[:-5]


def done_to_events(dest=None):
    """Each <id>.done of before #911 becomes a seen event (so it reaches the store); returns how many."""
    n = 0
    for d in sites(dest).values():
        for f in sorted(os.listdir(d)):
            if f.endswith(".done") and ID.fullmatch(f[:-5]) and os.path.exists(os.path.join(d, f[:-5] + ".json")):
                p = os.path.join(d, f)
                mark(f[:-5], "seen", why="marked done before #911", dest=dest, now=os.path.getmtime(p))
                os.remove(p)
                n += 1
    return n


def sync(dest=None, store=None, out=sys.stdout):
    """What the store has and this machine lacks comes here, and the reverse goes there; nothing is deleted.
    Returns (uploaded, downloaded)."""
    dest = dest or DEST
    done_to_events(dest)
    return exchange(dest, store or remote(), SYNCED, lambda path, site, name: fetched_ok(path, name), out=out)


def exchange(dest, store, synced, whole, key=None, out=sys.stdout, what="store"):
    """The files named `synced` that one side of dest/<site>/ and the store lacks, copied both ways in the order `key`
    gives their names (as they sort without one); a file either side has is never written again, nothing is deleted.
    `whole(path, site, name)`: whether a fetched file is what its name says (one that is not stays in the store, and
    comes with a later sync). Returns (uploaded, downloaded)."""
    here = {s: {f for f in os.listdir(d) if synced.fullmatch(f)} for s, d in sites(dest).items()}
    there = store.listing()
    up = [(os.path.join(dest, s, f), s, f) for s in sorted(here) for f in sorted(here[s] - there.get(s, set()), key=key)]
    down = [(s, f) for s in sorted(there) for f in sorted(there[s] - here.get(s, set()), key=key)]
    if up:
        store.put(up)
    got, bad = 0, []
    if down:
        d = _tmp()
        try:
            store.get(down, d)
            for s, f in down:
                p = os.path.join(d, s, f)
                if not (os.path.exists(p) and whole(p, s, f)):
                    bad.append(f"{s}/{f}")
                    continue
                os.makedirs(os.path.join(dest, s), exist_ok=True)
                shutil.move(p, os.path.join(dest, s, f + ".part"))
                os.replace(os.path.join(dest, s, f + ".part"), os.path.join(dest, s, f))
                got += 1
        finally:
            shutil.rmtree(d, ignore_errors=True)
    print(f"{what}: {len(up)} files up, {got} down" + (f", {len(bad)} not whole (left there): {', '.join(bad[:5])}"
                                                        if bad else ""), file=out)
    return len(up), got


def machine(n):
    """A short name of the machine: the GPU where the note has it, else the browser's platform."""
    m = n.get("machine") or {}
    if m.get("gpu"):
        # (Firefox names a class of GPUs, "Intel(R) HD Graphics, or similar": two machines of one class are told apart
        # by their cores and screen, #705: a 20-core laptop's 43 fps stood in the N100's rows)
        if m["gpu"].endswith("or similar") and (m.get("cores") or m.get("screen")):
            # (the screen's longer side first: a phone turned is the same phone)
            scr = "x".join(sorted((m.get("screen") or "?").split("x"), key=lambda v: -int(v) if v.isdigit() else 0))
            return f"{m['gpu'].removesuffix(', or similar')} ~ {m.get('cores') or '?'} cores {scr}"
        return m["gpu"]
    ua = n.get("ua") or ""
    for k in ("Android", "iPhone", "iPad", "Windows", "Mac OS", "Linux"):
        if k in ua:
            return k
    return "?"


def browser(n):
    """The browser's name from the note's user agent (the same GPU runs differently in two of them)."""
    ua = n.get("ua") or ""
    for k, name in (("Edg/", "Edge"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"), ("Safari/", "Safari")):
        if k in ua:
            return name
    return "?"


def version(n):
    v = n.get("version") or {}
    return v.get("tag") or (v.get("commit") or "?")[:7]


def perf_table(got):
    """Lines of the per-machine table: the performance tests and the shifts' summaries apart.

    A row per machine, browser, kind, game version and the address's drawing switches (src/gfx.js: runs with
    different switches are different measurements, #705), in one order: the menu's ticks and an address name the same
    set in their own (#1583); its figures are the latest run's, whole (a median per
    column took fps from one run and the slow frames from another, #350). got is newest first, as notes() gives.
    CPU ms is the page's own time a frame (src/perf.js): against 1000 / fps it says what a smaller picture can gain.
    draw ms is a frame's draw waited for. Older tests report half / full resolution windows.
    Current tests compare the same departure with the selected traffic and Low. A run that
    names its frame's parts (src/perf.js FrameParts, #1225) gets a line under its row: parts(p); one with hitches,
    their count and its three longest records: hitches(p). The city's page's reference run (src/perfTest.js
    CityPerfTest) is the kind "city ref"."""
    rows = {}
    for _, n in got:
        p = n.get("perftest") if n.get("kind") == "perftest" else n.get("perf") if n.get("kind") == "perf" else None
        if p and (p.get("frames") or p.get("pacing")):
            # (the reference run apart: line 17, the detailed model, the one result every machine has; the city's page's
            # reference run apart from the line game's, #1225)
            kind = ("city ref" if p.get("city") else "reference") if p.get("reference") else f"{n['kind']} {p.get('line', n.get('line', '?'))}"
            gfx = ",".join(sorted(filter(None, str(p.get("gfx") or (n.get("machine") or {}).get("gfx") or "").split(","))))
            traffic = str(p.get("traffic") or "")
            if p.get("carHz") and p.get("walkHz"):  # (results until December 2026: the test's slower steps, #1640)
                traffic += f" (cars {p['carHz']} Hz, walkers {p['walkHz']} Hz)"
            rows.setdefault((machine(n), browser(n), kind, version(n), gfx, traffic), []).append(
                {**p, "pageTiming": (n.get("machine") or {}).get("pageTiming")})
    pct = lambda p, k: f"{p['over'][k]}%" if p.get("over", {}).get(k) is not None else "-"  # noqa: E731
    out = [f"{'machine':48} {'browser':8} {'kind':12} {'version':8} {'runs':>4} {'fps':>6} {'>20 ms':>7} {'>33 ms':>7} {'CPU ms':>7} {'draw ms':>7} {'half / full':>11} {'GPU ms':>7} {'score':>11}  gfx"]
    for (m, b, k, v, x, traffic), ps in sorted(rows.items()):
        p = ps[0]  # (the latest)
        cpu, gpu, wait, half = p.get("cpuMs"), p.get("gpuMs"), p.get("drawWaitMs"), p.get("half")
        halves = f"{half['fps']} / {half['full']['fps']}" if half and half.get("full") else "-"
        score = score_of(p)
        out.append(f"{m[:48]:48} {b:8} {k:12} {v:8} {len(ps):>4} {p['fps']:>6} {pct(p, '20'):>7} {pct(p, '33'):>7} "
                   f"{cpu if cpu is not None else '-':>7} {wait if wait is not None else '-':>7} {halves:>11} "
                   f"{gpu if gpu is not None else '-':>7} {score:>11}  {x}".rstrip())
        if traffic:
            out.append(f"    traffic {traffic}")
        # (the automatic traffic level, src/trafficAuto.js: a ride lowered as it drove, or the test's sample kept)
        if isinstance(a := p.get("trafficAuto"), dict) and isinstance(a.get("share"), (int, float)):
            when = f"{a['at']} s into the ride" if a.get("from") else "by the test's sample at Medium"
            out.append(f"    automatic traffic: {a.get('level')}, {a.get('fps')} fps with the steps "
                       f"{round(100 * a['share'])} % of the time, {when}")
        if isinstance(peak := p.get("renderPeak"), dict):
            heap = f", sampled JS heap {p['heapPeakMB']} MB" if p.get("heapPeakMB") is not None else ""
            out.append(f"    peaks in latest run  {peak.get('geometries')} geometries, {peak.get('textures')} textures{heap}")
        if isinstance(pair := p.get("trafficComparison"), dict):
            for key in ("baseline", "low"):
                if isinstance(s := pair.get(key), dict):
                    out.append(f"    departure {s.get('level')}: {s.get('fps')} fps, pace {s.get('gameRate')}, "
                               f"{s.get('cars')} cars, {s.get('walkers')} walkers, {s.get('simMs')} ms simulation, "
                               f"{s.get('trafficMs')} ms traffic, {s.get('driven')} m in {s.get('elapsedMs')} ms")
        if isinstance(t := p.get("timing"), dict):
            out.append(f"    test minute: wall {t.get('wallMs')} ms, animation {t.get('elapsedMs')} ms")
        if isinstance(page := p.get("pageTiming"), dict):
            out.append(f"    page: {page.get('navigation')}, discarded {page.get('discarded')}, monitor from {page.get('start')} ms, "
                       f"wall {page.get('wallMs')} ms, elapsed {page.get('elapsedMs')} ms, hidden {page.get('hiddenMs')} ms, "
                       f"visible timer gaps >=1 s: {page.get('count')}")
            for gap in (page.get("gaps") or [])[:3]:
                out.append(f"      {gap.get('phase')} at {gap.get('at')} ms: wall {gap.get('wallMs')} ms, elapsed {gap.get('ms')} ms")
            if events := page.get("events"):
                out.append("      " + ", ".join(f"{e.get('event')} {e.get('at')} ms" for e in events))
        if isinstance(q := p.get("pacing"), dict):
            out.append(f"    driving with stalls: {q.get('fps')} fps, pace {q.get('gameRate')}, over 33.4 ms {q.get('over33')}/{q.get('frames')}, "
                       f"at least 250 ms {q.get('gaps250')}, max {q.get('maxMs')} ms")
        if isinstance(r := p.get("mirror"), dict):
            out.append(f"    mirror ms: fresh {r.get('freshMs')} ({r.get('fresh')}), cached {r.get('cachedMs')} ({r.get('cached')})")
        if p.get("parts"):
            out.append(f"{'':4}{parts(p)}")
        if any(k in p for k in ("outsideMs", "longFrames", "longTasks", "tileFetch", "files")):
            out.append(f"{'':4}{outside(p)}")
        if p.get("tiles"):
            out.append(f"{'':4}{tiles(p)}")
        if p.get("gpu") or p.get("compiles"):
            out.append(f"{'':4}{gpu_line(p)}")
        if (p.get("hitches") or {}).get("n"):
            out.extend(f"{'':4}{h}" for h in hitches(p))
    return out


def webgpu_lines(got):
    """Which machines and browsers could draw with WebGPU (src/webgpu.js, #1539), from any note that says so: a line with
    the counts, then one per machine and browser, by its latest note with an answer ("asked": sent before it came)."""
    said, order = {}, ("yes", "software", "no adapter", "none", "not on this address", "failed", "asked")
    for _, n in got:
        w = (n.get("machine") or {}).get("webgpu")
        if not isinstance(w, dict) or not w.get("state"):
            continue
        state = "asked" if w["state"] == "later" else w["state"]
        if state == "yes" and w.get("software"):
            state = "software"
        if state == "none" and w.get("secure") is False:
            state = "not on this address"
        chip = " ".join(str(v) for v in (w.get("vendor"), w.get("architecture")) if v)
        more = [chip, "the level for older chips" if w.get("level") == "compatibility" else "", *(w.get("features") or [])] if w["state"] == "yes" else [w.get("why")]
        key = (machine(n), browser(n))
        if key not in said or said[key][0] == "asked" != state:
            said[key] = (state, ", ".join(str(m) for m in more if m))
    if not said:
        return []
    states_ = [s for s, _ in said.values()]
    rank = lambda s: order.index(s) if s in order else len(order)  # noqa: E731
    return [f"WebGPU, by machine and browser ({len(said)}): " + ", ".join(f"{s} {states_.count(s)}" for s in sorted(set(states_), key=lambda s: (rank(s), s))),
            *(f"    {m[:48]:48} {b:8} {s}" + (f": {x}" if x else "") for (m, b), (s, x) in sorted(said.items(), key=lambda i: (rank(i[1][0]), i[0])))]


def score_of(p):
    """A run's processor score (src/perf.js cpuScore, #1225 step 5): "1210" as its summary was made, "1250 / 1210" a
    test's at its departure and after its minute; "-" for a run from before the score."""
    a, b = p.get("cpuScoreBefore"), p.get("cpuScore")
    return f"{a} / {b}" if a is not None and b is not None else str(b) if b is not None else "-"


def trace_lines(n, most=10):
    """A note's recording (src/perf.js Trace, #1225 step 7): what and where, the intervals and own time, each part's
    mean a frame and longest, then its `most` slowest frames, each an interval with the frame before it (its own time and
    parts of 0.5 ms or more, as a hitch's record has them) and the events between the two, by the longer of the interval
    and that frame's own time (a browser's frame times may hold a frame longer than the interval after it):
    "66.7 ms at 12.3 s, 1212 m: the frame before 59.5 ms own (trams 31 · draw 10.6); tile 1446,1078 12.1 ms"."""
    tr, p = n.get("trace") or {}, n.get("perf") or {}
    cols, rows = tr.get("cols") or [], tr.get("rows") or []
    out = [f"{n.get('id')}: {machine(n)}, {browser(n)}, {version(n)}, line {n.get('line')}: {tr.get('frames')} frames over {tr.get('seconds')} s"
           + (" (cut at the rows' cap)" if tr.get("cut") else "")]
    if (n.get("note") or "").strip():
        out.append(f"  the player: {' '.join(n['note'].split())[:300]}")
    if not rows:
        return out
    at = {c: i for i, c in enumerate(cols)}
    val = lambda r, c: r[at[c]] if at.get(c) is not None and at[c] < len(r) and r[at[c]] is not None else 0  # noqa: E731
    pct = lambda v, q: sorted(v)[min(len(v) - 1, int(len(v) * q))]  # noqa: E731
    dts, owns = [val(r, "dt") for r in rows], [val(r, "own") for r in rows]
    out.append(f"  interval ms p50 {pct(dts, 0.5)}, p90 {pct(dts, 0.9)}, longest {max(dts)}; own ms a frame {round(sum(owns) / len(owns), 2)} "
               f"(p90 {pct(owns, 0.9)})" + (f"; the shift's {p.get('fps')} fps over {p.get('seconds')} s" if p.get("fps") else ""))
    names = sorted(cols[5:], key=lambda c: -sum(val(r, c) for r in rows))
    out.append("  parts ms a frame, mean (longest): " + " · ".join(f"{c} {round(sum(val(r, c) for r in rows) / len(rows), 2)} ({max(val(r, c) for r in rows)})" for c in names))
    ev = tr.get("events") or []
    out.append(f"  the {min(most, len(rows))} slowest frames (the interval or the frame before it, the longer):")
    for k in sorted(range(len(rows)), key=lambda k: -max(val(rows[k], "dt"), val(rows[k - 1], "own") if k else 0))[:most]:
        r, b = rows[k], rows[k - 1] if k else None
        t0 = val(b, "t") if b else val(r, "t") - val(r, "dt")
        where = f", {val(r, 's')} m" if at.get("s") is not None and r[at["s"]] is not None else ""
        parts_ = " · ".join(f"{c} {val(b, c)}" for c in sorted(cols[5:], key=lambda c: -val(b, c)) if val(b, c) >= 0.5) if b else ""
        before = f"the frame before {val(b, 'own')} ms own" + (f" ({parts_})" if parts_ else "") if b else "the first frame"
        evs = "; ".join(f"{e[1]} {e[2]}" + (f" {e[3]} ms" if e[3] is not None else "") for e in ev if t0 <= e[0] <= val(r, "t"))
        out.append(f"    {val(r, 'dt')} ms at {round(val(r, 't') / 1000, 1)} s{where}: {before}" + (f"; {evs}" if evs else ""))
    return out


def gpu_line(p):
    """A run's GPU time per pass (src/perf.js GpuPasses, #1225 step 6) and its programs compiled, on one line: "gpu ms a
    frame, mean (p90): main 2.1 (2.8) · landmarks 0.3 (0.4) · mirror 0.9 (1.2) · draw 2.4 (3.1); compiled 3 programs,
    120 ms (the page 130, 2100 ms)" (draw: a frame's passes but the mirror's); without a timer "gpu: no timer, a draw
    waited for 9.1 ms (p90 14) in 58 samples; …"."""
    g, c, out = p.get("gpu") or {}, p.get("compiles") or {}, []
    if g.get("timer"):
        out.append("gpu ms a frame, mean (p90): " + " · ".join(f"{k} {v.get('ms')} ({v.get('p90')})" for k, v in g.items() if isinstance(v, dict)))
    elif g.get("wait"):
        w = g["wait"]
        out.append(f"gpu: no timer, a draw waited for {w.get('ms')} ms (p90 {w.get('p90')}) in {w.get('n')} samples")
    if c:
        pg = c.get("page") or {}
        out.append(f"compiled {c.get('n')} programs, {c.get('ms')} ms (the page {pg.get('n')}, {pg.get('ms')} ms)")
    return "; ".join(out)


def tiles(p):
    """A run's tiles' ways (src/perf.js PerfLog.waySummary, #1225 step 4), on one line, each phase's mean ms (p90):
    "tiles: ground 24 (fetch 85 (140) · worker 40 (60) · queue 10 (30) · wait 16 (33) · make 3.1 (5) · total 170 (260)),
    objects 20 (…), 9 at the start; queue: jobs 1.2 (most 4) · ready 0.3 (2) · objects 0.5 (3)"."""
    t = p.get("tiles") or {}
    phases = lambda x, keys: " · ".join(f"{k} {(x.get(k) or {}).get('ms')} ({(x.get(k) or {}).get('p90')})" for k in keys)  # noqa: E731
    g, o, d = t.get("ground") or {}, t.get("objects") or {}, t.get("depth") or {}
    queue = " · ".join(f"{k} {(d.get(k) or {}).get('mean')} ({'most ' if k == 'jobs' else ''}{(d.get(k) or {}).get('max')})" for k in ("jobs", "ready", "objects"))
    return (f"tiles: ground {g.get('n')} ({phases(g, ('fetch', 'worker', 'queue', 'wait', 'make', 'total'))}), objects {o.get('n')} "
            f"({phases(o, ('fetch', 'models', 'make', 'total'))}), {t.get('start')} at the start; queue: {queue}")


def outside(p):
    """What a run's frames spent outside the page's own scripts (src/perf.js Outside, #1225 step 3), on one line:
    "outside 3.1 ms a frame (p90 9) · long frames 12, 1840 ms (render 400; FrameRequestCallback 1200 · …) · long tasks
    3, 310 ms · tile files 24 (3 cached), 12.1 MB, 85 ms (p90 140) · gc 5, 60 MB" (gc: "?" where the browser's heap
    does not move, -: not read)."""
    out = []
    if "outsideMs" in p:
        out.append(f"outside {p['outsideMs']} ms a frame (p90 {p.get('outsideP90')})")
    lf = p.get("longFrames")
    if lf:
        top = " · ".join(f"{k} {v.get('ms')}" for k, v in list((lf.get("scripts") or {}).items())[:3])
        out.append(f"long frames {lf.get('n')}, {lf.get('ms')} ms (render {lf.get('render')}" + (f"; {top}" if top else "") + ")")
    lt = p.get("longTasks")
    if lt:
        out.append(f"long tasks {lt.get('n')}, {lt.get('ms')} ms")
    tf = p.get("tileFetch")
    if tf:
        out.append(f"tile files {tf.get('n')} ({tf.get('cached')} cached), {tf.get('mb')} MB, {tf.get('ms')} ms (p90 {tf.get('p90')})")
    if p.get("files"):
        out.append(files(p))
    if "gc" in p:
        out.append("gc " + (f"{p['gc'].get('n')}, {p['gc'].get('mb')} MB" if p["gc"] else "?"))
    return " · ".join(out)


FILE_KINDS = ("code", "data", "timetable", "tiles", "assets", "other")


def files(p):
    """How the page's files came since it loaded (src/perf.js Outside.filesNow, #339), on one part of the line:
    "files: code 165 (0 cache, 163 unchanged, 2 new, 0.1 MB) · tiles 40 (0, 38, 2, 0.4 MB); unchanged 3.2 s, new 1.1 s"
    (cache: from the browser's cache with no request; unchanged: asked and answered 304; new: downloaded; the times
    are the requests' added up, which overlap). "(partial)" where the browser's record was full before it was read."""
    f = p.get("files") or {}
    parts, same, new = [], 0, 0
    for i, k in enumerate(k for k in FILE_KINDS if isinstance(f.get(k), dict)):
        v = f[k]
        n = sum(v.get(x) or 0 for x in ("cache", "same", "new", "unknown"))
        inner = f"{v.get('cache')} cache, {v.get('same')} unchanged, {v.get('new')} new" if i == 0 else f"{v.get('cache')}, {v.get('same')}, {v.get('new')}"
        parts.append(f"{k} {n} ({inner}, {v.get('mb')} MB)")
        same += v.get("sameMs") or 0
        new += v.get("newMs") or 0
    return (f"files{' (partial)' if f.get('partial') else ''}: " + " · ".join(parts)
            + f"; unchanged {round(same / 1000, 1)} s, new {round(new / 1000, 1)} s")


def files_summary(got):
    """One line over the notes that count their files (#339): how many loads found the site's files in the browser
    (nine in ten of its code, data and tiles from the cache or answered unchanged), and the files of all of them.
    got: [(site, note)] as notes() gives; "" where no note counts them."""
    loads, held, tot = 0, 0, {"cache": 0, "same": 0, "new": 0, "mb": 0.0}
    for _, n in got:
        p = n.get("perf") or n.get("perftest") or {}
        f = p.get("files") if isinstance(p, dict) else None
        if not isinstance(f, dict):
            continue
        own = [f[k] for k in ("code", "data", "tiles") if isinstance(f.get(k), dict)]
        have = sum((v.get("cache") or 0) + (v.get("same") or 0) for v in own)
        every = have + sum(v.get("new") or 0 for v in own)
        if not every:
            continue
        loads += 1
        held += have >= 0.9 * every
        for v in own:
            for k in ("cache", "same", "new"):
                tot[k] += v.get(k) or 0
            tot["mb"] += v.get("mb") or 0
    if not loads:
        return ""
    return (f"files in the browser (#339): {held} of {loads} loads had nine in ten of the site's files already; in all "
            f"{tot['cache']} from the cache, {tot['same']} answered unchanged, {tot['new']} downloaded, {round(tot['mb'], 1)} MB over the wire")


def hitches(p, most=3):
    """A run's hitches (src/perf.js PerfLog, #1225 step 2): their count and the longest, then its `most` longest records,
    each with where it was, its frame's own time and parts and what was made in it:
    "hitch 182.4 ms at 41.3 s, 1212 m, tile 1446,1077: own 160.2 ms (draw 120.1 · trams 30.2); made 2 programs; tile 1446,1078 12.1 ms"."""
    h = p.get("hitches") or {}
    out = [f"hitches: {h.get('n')}, the longest {h.get('longest')} ms, {h.get('over')} ms over the median in all"]
    for r in (h.get("worst") or [])[:most]:
        where = ", ".join(x for x in (f"{r['s']} m" if r.get("s") is not None else "", f"tile {r['tile']}" if r.get("tile") else "") if x)
        parts_ = " · ".join(f"{k} {v}" for k, v in (r.get("parts") or {}).items())
        own = f"own {r['own']} ms" + (f" ({parts_})" if parts_ else "") if r.get("own") is not None else "own ?"
        made = ", ".join(f"{v} {k}" for k, v in (r.get("made") or {}).items())
        evs = "; ".join(f"{e.get('kind')} {e.get('id')}" + (f" {e['ms']} ms" if e.get("ms") is not None else "") for e in r.get("events") or [])
        # (step 3: the interval outside that frame's scripts, a heap drop in it, the browser's long frame over it)
        lf = r.get("longFrame")
        beyond = "; ".join(x for x in (f"outside {r['outside']} ms" if r.get("outside") is not None else "", f"gc {r['gc']} MB" if r.get("gc") else "",
                                       f"compiling {r['compile']} ms" if r.get("compile") else "",
                                       f"long frame {lf.get('ms')} ms (render {lf.get('render')}: "
                                       + " · ".join(f"{k} {v}" for k, v in list((lf.get("scripts") or {}).items())[:2]) + ")" if lf else "") if x)
        out.append(f"  hitch {r.get('ms')} ms at {round((r.get('t') or 0) / 1000, 1)} s" + (f", {where}" if where else "") + f": {own}"
                   + (f"; made {made}" if made else "") + (f"; {evs}" if evs else "") + (f"; {beyond}" if beyond else ""))
    return out


def parts(p, most=10):
    """A run's named parts of a frame, the costliest first: "game 4.1 (p90 6.2) · draw 3.3 (5.0) · … · other 0.4" (ms a
    frame, over every counted frame; src/perf.js PerfLog.partsSummary)."""
    got = p.get("parts") or {}
    named = [(k, v) for k, v in got.items() if k != "other"][:most]
    out = [f"{k} {v.get('ms')} ({v.get('p90')})" for k, v in named]
    if "other" in got:
        out.append(f"other {got['other'].get('ms')}")
    return "parts ms (p90): " + " · ".join(out)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ["mark"]:
        mp = argparse.ArgumentParser(prog="feedback.py mark", description="a note's state, as an event (#911)")
        mp.add_argument("id")
        mp.add_argument("state", choices=[*MARKS, "dup"])
        mp.add_argument("arg", nargs="?", help="dismissed: why; dup: the other note's id")
        mp.add_argument("--why", help="a remark (any state)")
        mp.add_argument("--version", help="resolved: the version it was looked at in (alpha-5, a commit)")
        a = mp.parse_args(argv[1:])
        dup = a.state in ("dup", "duplicate")
        try:
            path = mark(a.id, a.state, why=a.why or (None if dup else a.arg), version=a.version,
                        of=a.arg if dup else None)
        except ValueError as e:
            raise SystemExit(str(e)) from None
        print(f"{a.id}: {'duplicate' if dup else a.state} ({os.path.basename(path)}); feedback.py --sync takes it to the store")
        return
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--site", help="one site's notes (alpha, test, local)")
    ap.add_argument("--kind", help="one kind")
    ap.add_argument("--line", help="one line")
    ap.add_argument("--all", action="store_true", help="also the resolved, dismissed and duplicate notes")
    ap.add_argument("--open", action="store_true", help="the work list: every report still open, oldest first")
    ap.add_argument("--perf", action="store_true", help="the per-machine performance table")
    ap.add_argument("--trace", metavar="ID", help="a note's recording (Record 30 s): its parts and its longest intervals")
    ap.add_argument("--sync", action="store_true", help="the data store both ways, then GitHub's citations")
    args = ap.parse_args(argv)
    if args.sync:
        sync()
        try:
            refresh_citations()
        except (RuntimeError, OSError, ValueError, KeyError, TypeError) as e:
            print(f"GitHub's citations not refreshed: {e}")
        return
    if args.trace:
        n = next((n for _, n in notes(site=args.site, everything=True) if n.get("id") == args.trace), None)
        if not n or not n.get("trace"):
            raise SystemExit(f"{args.trace}: no note of that ID with a recording in {DEST}")
        print("\n".join(trace_lines(n)))
        return
    got = [(s, n) for s, n in notes(site=args.site, everything=args.all)
           if (not args.kind or n.get("kind") == args.kind) and (not args.line or str(n.get("line")) == args.line)]
    if not got:
        print("no notes")
        return
    if args.perf:
        print("\n".join(perf_table(got)))
        if line := files_summary(got):
            print(line)
        for line in webgpu_lines(got):
            print(line)
        return
    st = states(got)
    if args.open:
        rows = sorted(((s, n) for s, n in got if n.get("id") in st), key=lambda sn: sn[1]["id"])
        for s, n in rows:
            state, said = st[n["id"]]
            text = " ".join((n.get("note") or "").split())
            print(f"{n['id']} [{s}] {version(n)} {state:9} {said[:40]:40} line {n.get('line')}: {text[:90]}")
        print(f"\n{len(rows)} open of {len(got)} notes; feedback.py mark ID seen|resolved|dismissed|dup")
        return
    kinds = {}
    for s, n in got:
        kinds.setdefault(n.get("kind") or "other", []).append((s, n))
    for k in sorted(kinds, key=lambda k: -len(kinds[k])):
        print(f"\n{k} ({len(kinds[k])})")
        for s, n in kinds[k]:
            where = f"line {n.get('line')}" + (f" s {n['tram']['s']}" if isinstance(n.get("tram"), dict) else "")
            note = " ".join((n.get("note") or "").split())
            errs = f", {len(n['errors'])} errors" if n.get("errors") else ""
            if n.get("lost"):  # (asked for again, src/patient.js: how many, and those that never came, #1590)
                files = {x.get("file"): x.get("why") for x in n["lost"] if isinstance(x, dict)}
                errs += f", {len(files)} files lost" + (f" ({never} never came)" if (never := sum(w != "came" for w in files.values())) else "")
            p = n.get("perftest") or (n.get("perf") if n.get("kind") == "perf" else None)
            if p and not note:
                note = f"{p.get('fps')} fps, {p.get('over', {}).get('33')} % over 33 ms, {p.get('seconds')} s"
            state, said = st.get(n.get("id"), ("", ""))
            tag = f" {state}" + (f" ({said})" if said else "") if state else ""
            print(f"  {n.get('id')} [{s}] {version(n)} {where}, {machine(n)}{errs}{', shot' if n.get('shot') else ''}{tag}")
            if note:
                print(f"    {note[:300]}")
    print(f"\n{len(got)} notes in {DEST}")


if __name__ == "__main__":
    main()
