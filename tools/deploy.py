# SPDX-License-Identifier: AGPL-3.0-or-later
"""Upload the game to the web host over FTPS (#131): python -P -E tools/deploy.py [--target NAME] [--dry-run] [--reports]
    python -P -E tools/deploy.py --target alpha --tag alpha-N [--yes] [--no-data]   # a release in one command (#721)
    python -P -E tools/deploy.py --pull [--target NAME]   # only fetch review verdicts, feedback notes, submissions,
                                                          # and copy the host's timetable archive (#1471); always live,
                                                          # with --dry-run refused (#1654)
    python -P -E tools/deploy.py --review-set [FILE ...]  # a branch's review sets onto the test site (#1076)
    python -P -E tools/deploy.py --viewer [--target alpha] [--dry-run]   # the asset viewer alone, into viewer/ (#726)

Config (git-ignored, in the checkout's root): deploy.local.json
    {"host": "<the FTP server's own name>", "user": "<FTP user>", "netrc": "testing.pipethebytes.com",
     "dir": "/httpdocs", "url": "https://testing.pipethebytes.com/",
     "targets": {"alpha": {"user": "<FTP user>", "netrc": "sim.8b.cz", "url": "https://sim.8b.cz/", "public": true}}}
    The top level is the target "test" (the default, which tools/autodeploy.py deploys); a named target takes
    the top level's keys it does not set, but "netrc". "host": the name the server's certificate covers, the hosting
    company's and not the site's; it is checked before the login, and another name stops the run. "netrc": the ~/.netrc
    machine to read instead of the host (an entry under the site's name; two users on one FTP host).
Password: TRAM_DEPLOY_PASSWORD, else ~/.netrc (machine <netrc or host> login <user>), else asked; never
stored by this tool.
The test site's access protection is the web host's (Plesk: Password-Protected Directories); after a deploy
the URL is checked to answer 401 without a login.
A "public" target (the closed alpha, #350) has no login: no review tools go up (review.php, reviews.html, overview.html,
reports/review/), search engines are asked not to index it, it is deployed only from a tagged commit (the
version testers name) whose tag has its section in CHANGELOG.md and CHANGELOG.en.md (#931; a section dated
"(koncept)" or "(draft)" does not count) and whose GitHub check runs all passed (#721: `tools`, the tests workflow's job,
among them), and after a deploy the URL is checked to serve the page and none of the review tools.
--tag X is the release in one command (#721, `release`): the tag pushed, its check runs passed, its changelog sections,
then in a checkout of the tag beside this one (../tg-X): the config copied, the tag's data fetched, its data release
built (tools/data_release.py), a dry run, a yes asked (--yes: none), the deploy, the data release uploaded onto GitHub's
release of the tag (--no-data: neither), and the checkout removed.
Every target gets data/LICENCES.md, the licence and the credits of the data it serves (ODbL 4.2; sources.notice).
Player feedback (src/report.js): tools/feedback.php goes up as feedback.php on every target and stores notes in
feedback/ (no direct access); --pull moves them into <feedback>/<target>/ (tools/feedback.py DEST, beside the data cache; it lists them)
and then syncs that folder with the data store's feedback/, for every machine (feedback.sync, #911). It also copies what
is new of the host's timetables/ (the nightly archive, never changed there) into the machine's timetables folder and the
store's timetables/ (tools/timetable_archive.py, #1471).
The timetable archive (#1201): tools/timetable.php goes up as timetable.php on every target; the host's scheduled task
runs it each night and it keeps PID's tram timetables in timetables/ (docs/deployment.md, Timetable archive).
Vehicle packages submitted from the Vehicles... page (#580): tools/submit.php goes up as submit.php on every target and
stores them in submissions/ (no direct access); --pull moves them into <submissions>/<target>/ (tools/submissions.py
DEST, which reviews them). Accepted packs the project hosts (assets/catalogue.json's urls hosted/<name>) go up from
<submissions>/hosted/; a deploy refuses when one is missing there.

What goes up: tools/make_dist.py's files, the game's code in a few packs made from the commit at this deploy
(tools/pack_code.py, #1682; those of the version before stay one deploy longer, for the pages open on it),
version.json (commit, data snapshot, date) and an .htaccess (brotli, revalidation). The data heavy packs go up as <name>.brotli (#275), with plain copies
of the two JSON files that timetable_pack.php reads from disk (#1385). The
.htaccess hands that file to every request for <name>, and the rest stays plain, for the host to compress on the
fly. The server keeps .deploy-manifest.json (path -> sha256, of what is on the server): only
changed files are uploaded (each to a .part name, then renamed), files no longer in the site are
deleted, the manifest is written last, and every 20 files on the way of what is up by then. A connection the host
drops is opened again and the step tried again (#861); a deploy that stops all the same is resumed by the next run.
A deploy that changes anything first writes "uncertain" into the manifest for every name it will change, so the next
one, of this version or of another (a rollback), sends or deletes each of them wherever this one stopped (#1654). A
deploy.py from before #1654 (--tag runs the tag's own) cannot read a manifest whose replacing stopped: end the newer
version's deploy first, then roll back.
Then, before the first file, it puts up the host's own version.json with "updating" (the
commit going up and since when, #1459): the page then tells its player the game is being updated. The new
version.json replaces it last; a deploy that stops leaves the mark, and the next one clears it.
A rollback is a deploy from the older commit.
--reports also uploads reports/headless/*.json (for ?review=reports/headless/line17-lint.json).
Review verdicts (#136): tools/review.php goes up as review.php and stores them in reviews/ (no direct
access); --pull-reviews only fetches reviews/*.json into reports/reviews/, merged with what is there.
The review directory's index (reports/review/index.json) is shared with the branches (#1076): --review-set, run in a
branch's worktree (the config then from ../tg-deploy when the checkout has none), uploads only its sets (by default
those it changed since origin/main) and adds or replaces only their entries in the host's index, leaving the
manifest alone; a deploy keeps the host's entries of sets it does not send while their files are on the host and
their issue is open (tools/review_sets.py kept).
The asset viewer alone (#726): --viewer sends its page and the modules it loads (make_dist.viewer_files, no data) into a
folder of their own, viewer/, with a version.json there, and touches nothing else: the game beside it keeps its own
modules, so the viewer can be newer than the last release. viewer/ has its own manifest, so only changed files go up, a
file the viewer no longer loads is deleted there, and a deploy of the site leaves the folder alone. On a public target it
needs no tag, but a commit of origin/main whose check runs passed.
"""
import argparse
import base64
import concurrent.futures
import datetime
import ftplib
import getpass
import hashlib
import io
import json
import netrc
import os
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request

import brotli

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import feedback  # noqa: E402
import reviews  # noqa: E402
import review_sets  # noqa: E402
import submissions  # noqa: E402
import timetable_archive  # noqa: E402
import pack_code  # noqa: E402
from make_dist import ROOT, VIEWER_PAGE, files, viewer_files  # noqa: E402

CONFIG = os.path.join(ROOT, "deploy.local.json")
MANIFEST = ".deploy-manifest.json"
# the data heavy packs, served compressed, to the smallest size (#275; docs/knowledge.md, The test host)
PACKED_DIRS, PACKED_TYPES = ("data/", "assets/"), (".json", ".bin", ".glb", ".gltf")
PACKED_LIB = "lib/"  # (and the scripts of three.js: they change with its version alone, #1682)
PACKED_SUFFIX = ".brotli"  # (not .br: the host's Apache takes that for the Breton language)
TIMETABLE_INPUTS = {"data/truth.json": "vehicleRuns", "data/city.depots.json": "stops"}
HTACCESS = """# tools/deploy.py: every request for <name> gets <name>.brotli where present, including PHP's two JSON inputs;
# the files keep their names between deploys, so revalidate; the pages are framed only by the site's own (a page's
# meta tag cannot say frame-ancestors, #1027; the rest of its Content-Security-Policy is in the page, #713)
<IfModule mod_mime.c>
  AddType text/javascript .js
  AddType application/json .json
  AddType model/gltf+json .gltf
  AddType model/gltf-binary .glb
  AddType application/octet-stream .bin
  AddType application/manifest+json .webmanifest
  AddType font/woff2 .woff2
  AddEncoding br .brotli
</IfModule>
RewriteEngine On
RewriteCond %{REQUEST_FILENAME}.brotli -f
RewriteRule ^(.*)$ $1.brotli [L]
<IfModule mod_headers.c>
  Header set Cache-Control "no-cache"
  Header set Content-Security-Policy "frame-ancestors 'self'"
</IfModule>
# the code's packs carry a hash of what is in them (tools/pack_code.py, #1682): a browser that has one need not ask again
<FilesMatch "^pack-[A-Za-z]+\\.[0-9a-f]{10}\\.js(\\.map)?(\\.brotli)?$">
  <IfModule mod_headers.c>
    Header set Cache-Control "public, max-age=31536000, immutable"
  </IfModule>
</FilesMatch>
<Files ".deploy-manifest.json">
  Require all denied
</Files>
"""
# a public target is not indexed while it is a closed test (#350)
NOINDEX = """<IfModule mod_headers.c>
  Header set X-Robots-Tag "noindex, nofollow"
</IfModule>
"""
ROBOTS = b"User-agent: *\nDisallow: /\n"
TIMETABLES_HTACCESS = b'<FilesMatch "^\\.">\n  Require all denied\n</FilesMatch>\n'

# what serves review mode and its answers: never on a public target (#350)
REVIEW_TOOLS = ("review.php", "reviews.html", "reviews/", "reports/review/", "overview.html", "src/overview.js", "pano.html", "src/pano.js")
# files other tools upload beside the site, never deleted by a deploy (they are not in its manifest either): the
# project's overview, tools/overview.py, every few minutes (#826)
KEPT = ("overview.json",)


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, encoding="utf-8", check=True).stdout.strip()


def who():
    """Who deploys, for version.json: git's user.name, or "" where git has none (CI's runner: every deploy test
    stopped on it, #891)."""
    try:
        return git("config", "user.name")
    except subprocess.CalledProcessError:
        return ""


def target(cfg, name):
    """The config of one target: the top level is "test", a named one takes the top level's keys it does not set."""
    top = {k: v for k, v in cfg.items() if k != "targets"}
    if name in (None, "test"):
        return {**top, "name": "test"}
    named = cfg.get("targets") or {}
    if name not in named:
        raise SystemExit(f"no target {name!r} in {os.path.basename(CONFIG)}: test, {', '.join(named) or '(none)'}")
    return {**top, "netrc": None, **named[name], "name": name}


def checks(allow_dirty, public=False):
    """The commit to deploy; stops on uncommitted changes or data that differs from the manifest. A public
    target also needs a tag on the commit, and never takes uncommitted changes."""
    if public and allow_dirty:
        raise SystemExit("a public target is deployed only from a commit, never with --dirty")
    if not allow_dirty and git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("uncommitted changes: commit them, or --dirty for a test deploy")
    if not data_matches():
        raise SystemExit("data/ differs from data/MANIFEST.json: python -I tools/snapshot.py data-fetch")
    return git("rev-parse", "HEAD")


def data_matches(root=ROOT):
    """Verify the required build files. The upload selects its data from the same manifest (#917)."""
    import snapshot  # (here, not at the top: it reconfigures stdout when imported)
    return (os.path.exists(os.path.join(root, "data", "MANIFEST.json"))
            and all(kind == "new" for kind, _ in snapshot.data_diff(root)))


def packed(rel):
    return (rel.startswith(PACKED_DIRS) and rel.endswith(PACKED_TYPES) or rel.startswith(PACKED_LIB) and rel.endswith(".js")
            or bool(pack_code.NAME.match(rel)))


def pack(rels):
    """{name on the server: its bytes} at brotli's best quality, on every core (the compressor lets go of the GIL;
    the whole site takes 17 s on 24 threads, so nothing keeps the result between deploys)."""
    def one(rel):
        with open(os.path.join(ROOT, rel), "rb") as fh:
            return rel + PACKED_SUFFIX, brotli.compress(fh.read(), quality=11)
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as ex:
        return dict(ex.map(one, rels))


def tag(commit):
    """The tags on the commit, comma-separated, or ''."""
    return ", ".join(git("tag", "--points-at", commit).split())


CHANGELOGS = ("CHANGELOG.md", "CHANGELOG.en.md")  # (what changed in each release, for its testers; the menu shows it, #931)
DRAFT = ("(koncept)", "(draft)")  # (a section's date while the release is written: not yet one to deploy, #721)


def unlisted(tags, root=ROOT, read=None):
    """The changelogs with no section (`## <tag> (date)`) for any of the commit's tags, a draft's not counted.
    `read(name)`: a changelog's text (default: the file in root)."""
    want = {t.strip() for t in tags.split(",") if t.strip()}
    out = []
    for name in CHANGELOGS:
        if read:
            text = read(name)
        else:
            path = os.path.join(root, name)
            text = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
        heads = [line[3:].split(" ", 1) for line in text.splitlines() if line.startswith("## ")]
        if not want & {h[0] for h in heads if (h[1:] or [""])[0].strip() not in DRAFT}:
            out.append(name)
    return out


# GitHub's check runs on a commit (#721): a public target takes a commit whose runs all passed, among them NEEDED: the
# tests workflow's job (.github/workflows/tests.yml), which every push to main runs
REPO = "jnd-cz/prague-transport-sim"
NEEDED = ("tools",)
PASSED = ("success", "neutral", "skipped")


def gh_api(path):
    """GitHub's answer to an API path, through gh (signed in); stops when it cannot be read."""
    try:
        r = subprocess.run(["gh", "api", path], cwd=ROOT, capture_output=True, encoding="utf-8")
    except FileNotFoundError as e:
        raise SystemExit("gh is not installed: the commit's check runs cannot be read") from e
    if r.returncode:
        raise SystemExit(f"GitHub's check runs not read ({(r.stderr or '').strip()[:300]})")
    return json.loads(r.stdout)


def unchecked(commit, api=gh_api):
    """What keeps the commit from counting as checked: [] when GitHub's latest check runs on it all passed and NEEDED
    are among them."""
    runs = api(f"repos/{REPO}/commits/{commit}/check-runs?per_page=100").get("check_runs", [])
    bad = [f"no check run {n!r}" for n in NEEDED if n not in {r.get("name") for r in runs}]
    for r in runs:
        if r.get("status") != "completed":
            bad.append(f"{r.get('name')} is {r.get('status')}")
        elif r.get("conclusion") not in PASSED:
            bad.append(f"{r.get('name')}: {r.get('conclusion')}")
    return bad


def site(commit, reports=False, github=True, public=False):
    """{path: bytes or a local file path} of everything that goes up (github: the review index asks it for the
    issues' titles and the PRs' questions). A public target has no review tools and is not indexed."""
    from snapshot import DATA_KEEP

    with open(os.path.join(ROOT, "data", "MANIFEST.json"), encoding="utf-8") as fh:
        man = json.load(fh)
    data_paths = {f"data/{name}" for name in (man["files"].keys() | DATA_KEEP)}
    # The deploy checkout is reused. data-fetch can leave files retired by a previous manifest on disk.
    rels = [r for r in files() if (not r.startswith("data/") or r in data_paths)
            and not (public and r.startswith(REVIEW_TOOLS))]
    out = {rel: os.path.join(ROOT, rel) for rel in rels if not packed(rel)}
    out.update(pack([rel for rel in rels if packed(rel)]))
    code = pack_code.build(ROOT)  # (the page that starts the packs, in place of the checkout's, and the packs)
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as ex:
        bodies = ex.map(lambda rel: brotli.compress(code[rel], quality=11) if packed(rel) else code[rel], code)
        out.update({rel + (PACKED_SUFFIX if packed(rel) else ""): body for rel, body in zip(code, list(bodies), strict=True)})
    # PHP reads these on disk, outside Apache's rewrite. Derive both copies from the same read.
    for rel, field in TIMETABLE_INPUTS.items():
        compressed = out.get(rel + PACKED_SUFFIX)
        if not compressed:
            raise SystemExit(f"deploy: missing timetable input {rel}")
        raw = brotli.decompress(compressed)
        if not json.loads(raw).get(field):
            raise SystemExit(f"deploy: {rel} has no {field} for timetable.php")
        out[rel] = raw
    if reports:
        d = os.path.join(ROOT, "reports", "headless")
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if f.endswith(".json"):
                out[f"reports/headless/{f}"] = os.path.join(d, f)
    version = {"commit": commit, "subject": git("log", "-1", "--format=%s", commit),
               "data": {k: man[k] for k in ("snapshot", "built_at_commit", "published", "note") if k in man},
               "deployed": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
               "by": who()}
    if tag(commit):
        version["tag"] = tag(commit)
    version["packs"] = pack_code.hash_of(code)
    out["version.json"] = json.dumps(version, ensure_ascii=False, indent=1).encode()
    out["feedback.php"] = os.path.join(ROOT, "tools", "feedback.php")
    out["feedback/.htaccess"] = b"Require all denied\n"
    out["submit.php"] = os.path.join(ROOT, "tools", "submit.php")
    out["submissions/.htaccess"] = b"Require all denied\n"
    # the timetable archive (#1201): the host's scheduled task runs timetable.php, which writes timetables/ (not in
    # the manifest, so never deleted by a deploy); the page reads its files, its lock and download stay hidden
    out["timetable.php"] = os.path.join(ROOT, "tools", "timetable.php")
    out["timetable_pack.php"] = os.path.join(ROOT, "tools", "timetable_pack.php")  # (its packer, #1210)
    out["timetables/.htaccess"] = TIMETABLES_HTACCESS
    # the licence and the credits that go with the data the site serves (ODbL 4.2, #721; tools/sources.py notice)
    import sources
    out["data/LICENCES.md"] = sources.notice({}, tag(commit) or None, man).encode("utf-8")
    out.update(hosted())
    if public:
        out["robots.txt"] = ROBOTS
        out[".htaccess"] = (HTACCESS + NOINDEX).encode()
        return out
    out["review.php"] = os.path.join(ROOT, "tools", "review.php")
    out["reviews/.htaccess"] = b"Require all denied\n"
    # the review directory's index (reviews.html, #288), built at each deploy: a new set shows up by itself
    out["reports/review/index.json"] = json.dumps(review_sets.build(github=github), ensure_ascii=False, indent=1).encode()
    out[".htaccess"] = HTACCESS.encode()
    return out


def hosted(catalogue=os.path.join(ROOT, "assets", "catalogue.json"), folder=submissions.HOSTED):
    """{hosted/<name>: its file} for the catalogue's packs the project hosts (their authors allowed it, #580)."""
    with open(catalogue, encoding="utf-8") as fh:
        urls = [p.get("url", "") for p in json.load(fh).get("packages", [])]
    out = {}
    for u in urls:
        if not u.startswith("hosted/"):
            continue
        path = os.path.join(folder, u.removeprefix("hosted/"))
        if os.path.basename(path) != u.removeprefix("hosted/") or not os.path.isfile(path):
            raise SystemExit(f"deploy: the catalogue names {u}, which is not in {folder} (tools/submissions.py --accept puts it there)")
        out[u] = path
    return out


def digest(v):
    h = hashlib.sha256()
    if isinstance(v, bytes):
        h.update(v)
    else:
        with open(v, "rb") as fh:
            while b := fh.read(1 << 20):
                h.update(b)
    return h.hexdigest()


def order(rel):
    """Data and assets first, the code after them, the page and its version last: a visitor during the
    upload gets the old page or a complete new one, apart from the files of one part."""
    top = rel.split("/")[0]
    return ({"data": 0, "lib": 0, "assets": 1, "reports": 2, "src": 3}.get(top, 4), rel in ("index.html", "version.json"), rel)


def plan(local, remote):
    """(paths to upload, paths to delete) from {path: sha256} here and on the server."""
    up = sorted((r for r, h in local.items() if remote.get(r) != h), key=order)
    gone = sorted(r for r in remote if r not in local and r not in KEPT)
    return up, gone


def updating(served, commit, now=None):
    """The version.json that goes up before a deploy's first file (#1459): the host's own, so it still names the commit
    the host serves, with "updating": {"to": the commit going up, "since": when}. A page that reads it (src/deployState.js)
    tells the player the game is being updated. A mark left by a deploy that stopped keeps its "since": the host has been
    a mix since then. A first deploy (nothing served) marks an empty version."""
    v = as_json(served)
    v = v if isinstance(v, dict) else {}
    old = v.get("updating") if isinstance(v.get("updating"), dict) else {}
    when = old.get("since") or now or datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    v["updating"] = {"to": commit, "since": when}
    return json.dumps(v, ensure_ascii=False, indent=1).encode()


def password(cfg):
    if os.environ.get("TRAM_DEPLOY_PASSWORD"):
        return os.environ["TRAM_DEPLOY_PASSWORD"]
    # (.netrc keeps one entry per machine name: two FTP users on one host, the test site and the alpha's
    # sim.8b.cz (#350), each look up a name of their own)
    key = cfg.get("netrc") or cfg["host"]
    try:
        auth = netrc.netrc().authenticators(key)
        if auth and auth[0] in (None, "", cfg["user"]) and auth[2]:
            return auth[2]
    except (FileNotFoundError, netrc.NetrcParseError):
        pass
    if not sys.stdin or not sys.stdin.isatty():
        raise SystemExit(f"no password for {cfg['user']}@{cfg['host']}: TRAM_DEPLOY_PASSWORD or ~/.netrc "
                         f"(machine {key} login {cfg['user']}; nobody to ask)")
    return getpass.getpass(f"FTP password for {cfg['user']}@{cfg['host']}: ")


INDEX = "reports/review/index.json"
# A worktree without deploy.local.json can use the deploy checkout for --review-set, --viewer and --tag.
DEPLOY_CHECKOUT_CONFIG = os.path.join(os.path.dirname(ROOT), "tg-deploy", "deploy.local.json")


def fetch(ftp, rel):
    """A file's bytes from the host, None when it is not there."""
    buf = io.BytesIO()
    try:
        ftp.retrbinary(f"RETR {rel}", buf.write)
    except ftplib.error_perm:
        return None
    return buf.getvalue()


def as_json(raw):
    try:
        return json.loads(raw) if raw else None
    except ValueError:
        return None


def keep_review_sets(ftp, local, hashes, remote, up, gone):
    """A deploy of main keeps the sets the host's index lists that main does not send (#1076: every deploy of main
    dropped the branches' sets, uploaded by hand, from the review directory, #447): review_sets.kept on the host's
    index and the names in its reports/review/ after the deploy. Returns local, hashes and the plan with that index."""
    raw = ftp.again(INDEX, lambda: last(ftp, INDEX))
    folder = review_sets.PREFIX.rstrip("/")
    there = set(ftp.again(folder, lambda: listing(ftp, folder)))
    on_host = there - {r.rsplit("/", 1)[-1] for r in gone if r.startswith(review_sets.PREFIX)}
    shas = {r: h for r, h in hashes.items() if r.startswith(review_sets.PREFIX)}
    index, keep, closed = review_sets.kept(json.loads(local[INDEX]), as_json(raw), on_host, set(up), shas,
                                           info=review_sets.issues)
    said = [f"{what} {len(fs)} ({', '.join(f.rsplit('/', 1)[-1] for f in fs)})"
            for what, fs in (("kept the branches' sets:", keep), ("dropped, their issue closed:", closed)) if fs]
    if said:
        print("review index: " + "; ".join(said))
    local = {**local, INDEX: json.dumps(index, ensure_ascii=False, indent=1).encode()}
    hashes = {**hashes, INDEX: digest(local[INDEX])}
    # (the index is compared with the host's own, not with the manifest's record of it: a branch's upload changed it)
    # (a .part beside it: its replacing stopped, so it goes up again whatever it says, #1654)
    half = INDEX.rsplit("/", 1)[-1] + ".part" in there
    up, gone = plan(hashes, {**remote, INDEX: digest(raw) if raw is not None and not half else None})
    return local, hashes, up, gone


def is_pack(rel):
    """Whether a name on the server is one of the code's packs."""
    return bool(pack_code.NAME.match(rel.removesuffix(PACKED_SUFFIX)))


def keep_packs(served, hashes, remote, gone):
    """The code's packs (#1682) of the version the host serves until this deploy are kept one deploy longer: a page open on it
    may still ask for its later one. `served`: the host's version.json (unread: all stay). Returns the hashes with them and
    what is deleted."""
    v = as_json(served)
    build = v.get("packs") if isinstance(v, dict) else None
    # (version.json goes up after every pack: those of the build it names are whole, even where the record is not sure)
    keep = [r for r in gone if is_pack(r) and (f".{build}." in r if build else remote[r] != UNCERTAIN)]
    return {**hashes, **{r: remote[r] for r in keep}}, [r for r in gone if r not in keep]


def changed_sets():
    """The sets this checkout changed since it left origin/main, uncommitted and new ones too (--review-set's default)."""
    base = git("merge-base", "origin/main", "HEAD")
    names = git("diff", "--name-only", "--diff-filter=AMR", base, "--", review_sets.PREFIX).splitlines()
    names += git("ls-files", "--others", "--exclude-standard", "--", review_sets.PREFIX).splitlines()
    return sorted({n for n in names if n.endswith(".json") and n != INDEX})


def review_set_up(conf, names, connect, dry_run=False):
    """A branch's review sets onto the test host (#1076): the files, and the host's index with only their entries
    added or replaced (review_sets.with_sets). The server's manifest is left alone: a set file that is not in it is
    never deleted by a deploy, and a deploy of main keeps its entry while the host has the file (keep_review_sets)."""
    cfg = target(conf, None)  # (only the test site has the review tools)
    files = sorted({review_sets.PREFIX + os.path.basename(n) for n in names} if names else changed_sets())
    if not files:
        raise SystemExit("no review set changed on this branch: name the files (--review-set reports/review/NAME.json)")
    ours = review_sets.build(root=ROOT)
    missing = [f for f in files if f not in {s["file"] for s in ours["sets"]}]
    if missing:
        raise SystemExit(f"not a review set here (no such file, or no findings): {', '.join(missing)}")
    shas = {f: digest(os.path.join(ROOT, f)) for f in files}
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    ftp = Host(connect, cfg, password(cfg))
    try:
        def merged():
            return review_sets.with_sets(as_json(ftp.again(INDEX, lambda: last(ftp, INDEX))), ours, set(files), branch, shas)
        index = merged()
        print(f"{cfg['name']}: {len(files)} review sets of {branch} ({', '.join(os.path.basename(f) for f in files)}); "
              f"the index then lists {len(index['sets'])} sets")
        if dry_run:
            return
        made = set()
        for f in files:
            ftp.again(f, lambda f=f: upload(ftp, f, os.path.join(ROOT, f), made))
        # (the host's index read again just before it is replaced: another upload meanwhile stays in it)
        body = json.dumps(merged(), ensure_ascii=False, indent=1).encode()
        ftp.again(INDEX, lambda: upload(ftp, INDEX, body, made))
        back = as_json(ftp.again(INDEX, lambda: fetch(ftp, INDEX))) or {}
        lost = [f for f in files if f not in {s.get("file") for s in back.get("sets") or []}]
        if lost:
            raise SystemExit(f"the host's index lacks {', '.join(lost)} after the upload: run it again")
    finally:
        try:
            ftp.quit()
        except (ftplib.Error, OSError, AttributeError):  # (AttributeError: again() closed it and found no new one)
            pass


VIEWER = "viewer/"  # (the asset viewer's own folder on a host, --viewer)


def viewer_commit(public):
    """The commit whose viewer goes up alone, and what is against sending it to a public target ([] when nothing is)."""
    if git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("uncommitted changes: commit them")
    commit, bad = git("rev-parse", "HEAD"), []
    if public:
        if git("merge-base", commit, "origin/main") != commit:
            bad.append(f"{commit[:7]} is not on origin/main as fetched here")
        try:
            bad += unchecked(commit)
        except SystemExit as e:  # (GitHub not reached)
            bad.append(str(e))
    return commit, bad


def viewer_site(commit):
    """{path: bytes or a local file path} of the viewer alone: its page as viewer/index.html, the rest under the names it asks for."""
    out = {VIEWER + ("index.html" if rel == VIEWER_PAGE else rel): os.path.join(ROOT, rel) for rel in viewer_files()}
    version = {"commit": commit, "alone": True, "deployed": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
               **({"tag": tag(commit)} if tag(commit) else {})}
    out[VIEWER + "version.json"] = json.dumps(version, ensure_ascii=False, indent=1).encode()
    return out


def viewer_up(cfg, connect, dry_run=False):
    """--viewer: the asset viewer into its folder on the host, and nothing beside it."""
    public = bool(cfg.get("public"))
    commit, bad = viewer_commit(public)
    if bad:
        if not dry_run:
            raise SystemExit(f"not sent to {cfg['name']}: {'; '.join(bad)}")
        print(f"note: a deploy would stop here: {'; '.join(bad)}")
    local = viewer_site(commit)
    hashes = {r: digest(v) for r, v in local.items()}
    ftp = Host(connect, cfg, password(cfg))
    try:
        remote = {r: h for r, h in ftp.again("the viewer's manifest", lambda: remote_manifest(ftp, VIEWER)).items() if r.startswith(VIEWER)}
        up, gone = plan(hashes, remote)
        # (its version goes up every time, and the page after all it loads)
        up = [r for r in up if not r.endswith(("/version.json", "/index.html"))] + [VIEWER + "version.json"] + [r for r in up if r == VIEWER + "index.html"]
        size = sum(len(local[r]) if isinstance(local[r], bytes) else os.path.getsize(local[r]) for r in up)
        print(f"{cfg['name']} {commit[:7]}, the asset viewer alone: {len(up)} files to upload into {VIEWER} ({size / 1e3:.0f} kB), {len(gone)} to delete, "
              f"{len(hashes) - len(up)} unchanged; nothing outside {VIEWER} is touched")
        if dry_run:
            for what, rels in (("up ", up), ("del", gone)):
                for r in rels:
                    print(f"  {what}", r)
            return
        replace(ftp, local, hashes, remote, up, gone, VIEWER)
    finally:
        try:
            ftp.quit()
        except (ftplib.Error, OSError, AttributeError):  # (AttributeError: again() closed it and found no new one)
            pass
    if cfg.get("url"):
        got, want = status(cfg["url"], VIEWER), 200 if public else 401  # (the test site asks for a login)
        print(f"{cfg['url'].rstrip('/')}/{VIEWER} answers {got}{'' if got == want else f', wants {want}'}")
        if got != want:
            raise SystemExit(1)


def refused(e):
    """OpenSSL's reason a certificate was refused, in its own words."""
    return (getattr(e, "verify_message", None) or str(e)).rstrip(".")


def untrusted(cfg, e):
    """What to say when the FTP server's certificate is refused: what to change in the config when it is the name (62 a
    host name, 64 an address: OpenSSL's codes), else what to look at on this machine."""
    said = f"the FTP server's certificate was refused, before the login ({refused(e)}). "
    if getattr(e, "verify_code", None) not in (62, 64):
        return said + ("The name in the config is not the reason: check this machine's clock and root certificates, "
                       "then ask the hosting company")
    said += (f'"host" in {os.path.basename(CONFIG)} must be the server\'s own name, which its certificate covers: the hosting '
             "company's, not the site's (docs/deployment.md, To a web host). ")
    if cfg.get("netrc"):
        return said + f'"netrc": "{cfg["netrc"]}" stays as it is'
    where = "the top level" if cfg.get("name", "test") == "test" else f"the target {cfg['name']}"
    return said + (f'To keep the password under machine {cfg["host"]} in ~/.netrc, add "netrc": "{cfg["host"]}" to {where}')


def connect(cfg, pw):
    # (the context checks the certificate and its name here and on every data connection; auth() on its own, so a
    # refused one stops before the login)
    ftp = ftplib.FTP_TLS(cfg["host"], timeout=60, context=ssl.create_default_context())
    try:
        ftp.auth()
    except ssl.SSLCertVerificationError as e:
        ftp.close()
        raise SystemExit(untrusted(cfg, e)) from e
    ftp.login(cfg["user"], pw)
    ftp.prot_p()  # (the data connection encrypted too, not only the login)
    ftp.cwd(cfg.get("dir", "/"))
    return ftp


# A host that closes the connection mid-deploy (#861: the alpha's, twice after ~130 of 199 files, EOFError from
# ftplib): the step is tried again on a new connection, a few times with a growing pause. A refused certificate is an
# OSError too, but no drop: connect() and again() stop on it.
DROPS = (EOFError, OSError, ftplib.error_temp)
TRIES, PAUSE = 4, 5
# the manifest of what is up goes up every so many files, so a deploy that stops is resumed, not started over
MANIFEST_EVERY = 20
# what the manifest holds in place of a digest for a name a deploy is about to change: no file has it, so the next
# deploy, of any version (an older deploy.py too, but for a stop as the manifest itself was replaced: last()), sends the
# file again or deletes it
UNCERTAIN = "uncertain"


class Host:
    """The FTP connection, opened again when the host drops it (#861). Hands every other call to the connection."""

    def __init__(self, connect, cfg, pw):
        self.connect, self.cfg, self.pw = connect, cfg, pw
        self.ftp = connect(cfg, pw)

    def __getattr__(self, name):
        return getattr(self.ftp, name)

    def again(self, what, fn):
        """fn(), tried again on a new connection while the host drops it; stops after TRIES (a new connection that fails
        is one of them)."""
        for k in range(TRIES):
            try:
                if self.ftp is None:
                    self.ftp = self.connect(self.cfg, self.pw)
                return fn()
            except ssl.SSLCertVerificationError as e:  # (the data connection's: the login's is connect()'s)
                raise SystemExit(f"{what}: the certificate on the data connection was refused ({refused(e)}); not tried "
                                 "again") from e
            except DROPS as e:
                if k == TRIES - 1:
                    raise SystemExit(f"{what}: the host dropped the connection {TRIES} times ({e!r}); run the deploy "
                                     "again: the files recorded as up are not sent again") from e
                print(f"  ({what}: {e!r}; connecting again in {PAUSE * (k + 1)} s)", flush=True)
                time.sleep(PAUSE * (k + 1))
                try:
                    self.ftp.close()
                except Exception:  # (a connection already gone)
                    pass
                self.ftp = None


def remote_manifest(ftp, folder=""):
    return json.loads(last(ftp, folder + MANIFEST) or b"{}")  # ({}: a first deploy)


def last(ftp, rel):
    """The last whole copy of a JSON file only the host has (the manifest, the review index), None when there is none:
    under its name, or its .part where a run stopped, or was dropped, between the delete and the rename of upload()."""
    raw = fetch(ftp, rel)
    if raw is None:
        raw = fetch(ftp, f"{rel}.part")
        raw = raw if as_json(raw) is not None else None  # (half sent: a first one, that replaced nothing)
    return raw


def settle(ftp, rel):
    """That last copy under its name again: the next upload would write over the .part."""
    if fetch(ftp, rel) is None and last(ftp, rel) is not None:
        ftp.rename(f"{rel}.part", rel)


def upload(ftp, rel, value, made):
    if rel == INDEX or rel.endswith(MANIFEST):
        settle(ftp, rel)
    parts = rel.split("/")
    for i in range(1, len(parts)):
        d = "/".join(parts[:i])
        if d not in made:
            try:
                ftp.mkd(d)
            except ftplib.error_perm:
                pass  # (exists)
            made.add(d)
    src = io.BytesIO(value) if isinstance(value, bytes) else open(value, "rb")
    with src:
        ftp.storbinary(f"STOR {rel}.part", src)
    try:
        ftp.delete(rel)
    except ftplib.error_perm:
        pass  # (new)
    ftp.rename(f"{rel}.part", rel)


def replace(ftp, local, hashes, remote, up, gone, folder="", mark=None):
    """The files `up` sent in their order and those `gone` deleted, with the host's manifest never behind them: before
    the first of them it says UNCERTAIN for each name about to change, so wherever this stops, the next deploy, of this
    version or another, puts every one of them right. `mark` is called between that manifest and the first file. With
    nothing to change but version.json, which goes up every time, there is neither."""
    made = set()

    def record(m):
        body = json.dumps(m, indent=0).encode()
        ftp.again(folder + MANIFEST, lambda: upload(ftp, folder + MANIFEST, body, made))

    # (what is on the host as it goes: a deploy that stops leaves it there, and the next one sends only the rest, #861)
    now = dict(remote)
    if gone or any(r != folder + "version.json" for r in up):
        now.update(dict.fromkeys([*up, *gone], UNCERTAIN))
        record(now)
        if mark:
            mark(made)
    for i, r in enumerate(up, 1):
        ftp.again(r, lambda r=r: upload(ftp, r, local[r], made))
        now[r] = hashes[r]
        print(f"  [{i}/{len(up)}] {r}", flush=True)
        if i % MANIFEST_EVERY == 0 and i < len(up) - 1:
            record(now)

    def delete(r):
        # (a name a stopped deploy left uncertain may have a .part there, never renamed)
        for name in (r, f"{r}.part") if remote.get(r) == UNCERTAIN else (r,):
            try:
                ftp.delete(name)
            except ftplib.error_perm:
                pass

    for r in gone:
        ftp.again(r, lambda r=r: delete(r))
    record(hashes)


def listing(ftp, folder):
    """The names in a folder on the host, none when it is not there. A host says so with 550 or with 450 (the alpha's,
    whose submissions/ came after its last deploy: ftplib raises error_temp, and the hourly pull failed on it, #650)."""
    try:
        return [n.rsplit("/", 1)[-1] for n in ftp.nlst(folder)]
    except ftplib.error_perm:
        return []
    except ftplib.error_temp as e:
        if str(e).startswith("450"):
            return []
        raise


def pull_reviews(ftp, dest=os.path.join(ROOT, "reports", "reviews")):
    """reviews/*.json from the host merged into dest; prints the files that changed. A report (src/report.js,
    written once) is fetched once, its screenshot saved beside it as report-….jpg."""
    for n in sorted(listing(ftp, "reviews")):
        if not n.endswith(".json") or not reviews.NAME.fullmatch(n[:-5]):
            continue
        path = os.path.join(dest, n)
        if n.startswith("report-") and os.path.exists(path):
            continue
        buf = io.BytesIO()
        ftp.retrbinary(f"RETR reviews/{n}", buf.write)
        try:
            new = json.loads(buf.getvalue() or b"{}")
        except ValueError:
            print(f"reviews/{n}: not JSON, skipped")
            continue
        if n.startswith("report-") and isinstance(new, dict):
            for rec in (new.get("items") or {}).values():
                shot = rec.get("shot") if isinstance(rec, dict) else None
                if isinstance(shot, str) and shot.startswith("data:image/jpeg;base64,"):
                    os.makedirs(dest, exist_ok=True)
                    with open(os.path.join(dest, n[:-5] + ".jpg"), "wb") as fh:
                        fh.write(base64.b64decode(shot.split(",", 1)[1]))
                    rec["shot"] = n[:-5] + ".jpg"
            reviews.save(path, new)
            for rec in (new.get("items") or {}).values():
                print(f"{os.path.relpath(path, ROOT)}: {rec.get('kind')}, line {rec.get('line')}: {rec.get('note', '')[:80]}")
            continue
        cur = reviews.load(path)
        out = reviews.merge(cur, new if isinstance(new, dict) else {})
        if out != cur:
            reviews.save(path, out)
            done = sum(1 for v in out["items"].values() if v.get("v"))
            print(f"{os.path.relpath(path, ROOT)}: {len(out['items'])} findings, {done} with a verdict")


def pull_feedback(ftp, dest):
    """feedback/*.json moved from the host into dest (each saved before it is deleted there, so the caps of
    feedback.php count only what is not pulled yet); prints each note."""
    got = 0
    for n in sorted(listing(ftp, "feedback")):
        if not (n.endswith(".json") and feedback.ID.fullmatch(n[:-5])):
            continue
        buf = io.BytesIO()
        ftp.retrbinary(f"RETR feedback/{n}", buf.write)
        try:
            rec = json.loads(buf.getvalue())
        except ValueError:
            print(f"feedback/{n}: not JSON, left on the host")
            continue
        if not isinstance(rec, dict) or rec.get("id") != n[:-5] or not feedback.save(dest, rec):
            print(f"feedback/{n}: not a note, left on the host")
            continue
        ftp.delete(f"feedback/{n}")
        got += 1
        print(f"{os.path.relpath(os.path.join(dest, n), ROOT)}: {rec.get('kind')}, line {rec.get('line')}: "
              f"{' '.join(str(rec.get('note') or '').split())[:80]}")
    return got


def pull_submissions(ftp, dest):
    """submissions/<id>/ moved from the host into dest/<id>/ (saved before they are deleted there, so submit.php's caps
    count only what is not pulled yet); prints each."""
    got = 0
    for sid in sorted(listing(ftp, "submissions")):
        if not submissions.ID.fullmatch(sid):
            continue
        files = {}
        for f in ("meta.json", "pack.zip"):
            buf = io.BytesIO()
            try:
                ftp.retrbinary(f"RETR submissions/{sid}/{f}", buf.write)
                files[f] = buf.getvalue()
            except ftplib.error_perm:
                pass  # (an address: no pack)
        try:
            meta = json.loads(files.get("meta.json") or b"null")
        except ValueError:
            meta = None
        if not isinstance(meta, dict) or meta.get("id") != sid or not submissions.save(dest, meta, files.get("pack.zip")):
            print(f"submissions/{sid}: not a submission, left on the host")
            continue
        for f in files:
            ftp.delete(f"submissions/{sid}/{f}")
        ftp.rmd(f"submissions/{sid}")
        got += 1
        print(f"{os.path.relpath(os.path.join(dest, sid), ROOT)}: {submissions.describe(meta)}")
    return got


def pull_timetables(ftp, dest):
    """What is new in the host's timetables/ (tools/timetable.php's archive) copied into dest, each file checked by its name
    (tools/timetable_archive.py pull); the host's stays as it is. Returns the files copied."""
    there = set(listing(ftp, "timetables"))
    return timetable_archive.pull(lambda n: fetch(ftp, f"timetables/{n}") if n in there else None, dest)


def pull(cfg, connect):
    """One target's review verdicts (not on a public one), feedback notes, package submissions and timetable archive."""
    ftp = connect(cfg, password(cfg))
    try:
        if not cfg.get("public"):
            pull_reviews(ftp)
        pull_feedback(ftp, os.path.join(feedback.DEST, cfg["name"]))
        pull_submissions(ftp, os.path.join(submissions.DEST, cfg["name"]))
        pull_timetables(ftp, os.path.join(timetable_archive.DEST, cfg["name"]))
    finally:
        ftp.quit()


def sync_store(parts=(("feedback", feedback.sync), ("the timetable archives", timetable_archive.sync))):
    """What was pulled to the data store, for every machine (#911, #1471); a part that fails goes with the next pull."""
    for what, sync in parts:
        try:
            sync()
        except (SystemExit, OSError) as e:
            print(f"{what} to the data store failed: {e}")


def record_deploy(cfg, commit, local, up, size, gone, check=None):
    """The target's last deploy, for the overview (#1142; sysinfo.deploys_dir()/TARGET.json): the commit and its tag,
    the data snapshot, when, the site's files and bytes as served (the packed ones compressed), what this deploy sent
    and deleted, and what the check after it said. No host, user or name."""
    import sysinfo
    version = json.loads(local["version.json"])
    rec = {"target": cfg["name"], "public": bool(cfg.get("public")), "url": cfg.get("url"), "commit": commit,
           "tag": tag(commit) or None, "subject": version.get("subject"), "data": (version.get("data") or {}).get("snapshot"),
           "at": datetime.datetime.now().timestamp(), "files": len(local),
           "bytes": sum(len(v) if isinstance(v, bytes) else os.path.getsize(v) for v in local.values()),
           "uploaded": len(up) + 1, "uploadedBytes": size, "deleted": len(gone), "check": check}
    d = sysinfo.deploys_dir(ROOT)
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, f"{cfg['name']}.json")
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as fh:
        json.dump(rec, fh, ensure_ascii=False, indent=1)
    os.replace(path + ".tmp", path)


def status(url, path=""):
    """The HTTP status of url + path without a login."""
    try:
        return urllib.request.urlopen(url.rstrip("/") + "/" + path, timeout=20).status
    except urllib.error.HTTPError as e:
        return e.code
    except OSError as e:
        return f"unreachable ({e})"


def public_ok(url, get=status, also=()):
    """A public target's answers without a login: the page, version.json, the asset viewer and `also` served, every
    review tool and the stored notes not ([] when all is as it should be, else what is wrong)."""
    want = {"": 200, "version.json": 200, VIEWER_PAGE: 200, **dict.fromkeys(also, 200), "feedback/": 403, "submissions/": 403, **{p: 404 for p in ("review.php", "reviews.html", "reports/review/index.json", "overview.html", "overview.json")}}
    bad = []
    for p, w in want.items():
        got = get(url, p)
        # (a denied folder may answer 403 or 404: both keep the notes unread)
        if got != w and not (w == 403 and got == 404):
            bad.append(f"/{p} answers {got}, wants {w}")
    return bad


def protected(url):
    """The HTTP status of version.json without a login: 401 when the host protects the site."""
    return status(url, "version.json")


def worktree_for(t):
    """The release's own checkout: ../tg-<tag> beside this one (autodeploy moves ../tg-deploy under a long upload)."""
    return os.path.join(os.path.dirname(ROOT), f"tg-{t}")


def checkout_state(wt):
    """A checkout's HEAD ('' when it is none) and whether it has changes to tracked files."""
    def g(*a):
        return subprocess.run(["git", *a], cwd=wt, capture_output=True, encoding="utf-8").stdout.strip()
    return g("rev-parse", "HEAD"), bool(g("status", "--porcelain", "--untracked-files=no"))


def release(args, conf, run=subprocess.run, api=gh_api, ask=input):
    """--tag: an alpha released in one command (#721). The tag pushed, GitHub's check runs on its commit passed and its
    changelog sections written, then in a checkout of the tag beside this one (made, or reused at that commit): the
    config, `snapshot.py data-fetch`, a dry run, the deploy after a yes, the data release (tools/data_release.py build and
    upload), and the checkout removed. Each step runs the tag's own tools but the data release, which is this
    checkout's (a tag older than #721 has none). Stops at the first step that fails; the checkout is then kept."""
    t, cfg = args.tag, target(conf, args.target)
    commit = git("rev-parse", "--verify", "--quiet", f"{t}^{{commit}}") if git("tag", "-l", t) else ""
    if not commit:
        raise SystemExit(f"no tag {t} here: git fetch --tags, or tag the release's commit (docs/deployment.md, The closed alpha)")
    try:
        remote = git("ls-remote", "origin", f"refs/tags/{t}", f"refs/tags/{t}^{{}}").split("\n")
    except subprocess.CalledProcessError as e:
        raise SystemExit(f"origin not reached: {(e.stderr or '').strip()[:300]}") from e
    if commit not in {line.split("\t")[0] for line in remote if line}:
        raise SystemExit(f"{t} is not on GitHub at {commit[:7]}: git push origin {t}")
    if bad := unchecked(commit, api):
        raise SystemExit(f"{t} ({commit[:7]}) has no passed check run: {'; '.join(bad)} "
                         f"(https://github.com/{REPO}/commit/{commit}/checks)")
    if cfg.get("public") and (missing := unlisted(t, read=lambda n: git_show(commit, n))):
        raise SystemExit(f"{t} has no section, or a draft {DRAFT}, in {', '.join(missing)} at {commit[:7]}: write what "
                         "changed for its testers and tag that commit (#931)")
    wt = worktree_for(t)
    if os.path.exists(wt):
        here, dirty = checkout_state(wt)
        if here != commit or dirty:
            raise SystemExit(f"{wt} is there at {here[:7] or '?'}{' with changes' if dirty else ''}, not clean at {t}: "
                             f"remove it (git worktree remove --force {wt})")
    else:
        git("worktree", "add", "--detach", wt, commit)
    src = CONFIG if os.path.exists(CONFIG) else DEPLOY_CHECKOUT_CONFIG
    with open(src, "rb") as a, open(os.path.join(wt, os.path.basename(CONFIG)), "wb") as b:
        b.write(a.read())
    py, dr = sys.executable, os.path.join(ROOT, "tools", "data_release.py")

    def step(what, *cmd, cwd=wt):
        print(f"--- {what}", flush=True)
        if run(list(cmd), cwd=cwd).returncode:
            raise SystemExit(f"{what} failed; {wt} is kept: run the step again there, or this command again")

    step("the tag's data", py, "-I", "tools/snapshot.py", "data-fetch")
    if not args.no_data:
        step("the data release, built", py, "-I", dr, "build", "--root", wt, "--tag", t)
    step("dry run", py, "-P", "-E", "tools/deploy.py", "--target", cfg["name"], "--dry-run")
    what = f"{t} to {cfg.get('url') or cfg['name']}" + ("" if args.no_data else f", its data onto GitHub's release {t}")
    if not args.yes:
        if not (sys.stdin and sys.stdin.isatty()):
            raise SystemExit(f"the dry run is above; deploy {what} with --yes")
        if ask(f"Deploy {what}? [y/N] ").strip().lower() not in ("y", "yes"):
            raise SystemExit("not deployed")
    step("deploy", py, "-P", "-E", "tools/deploy.py", "--target", cfg["name"])
    if not args.no_data:
        step("the data release, uploaded", py, "-I", dr, "upload", "--root", wt, "--tag", t)
    if run(["git", "worktree", "remove", "--force", wt], cwd=ROOT).returncode:
        print(f"note: {wt} not removed (a file in use?): git worktree remove --force {wt}")
    print(f"{t} released. Open {cfg.get('url') or 'the site'}: the menu's version line names {t}, What's new opens, "
          "the console shows no errors.")


def git_show(commit, path):
    """A file's text at a commit, '' when it has none."""
    r = subprocess.run(["git", "show", f"{commit}:{path}"], cwd=ROOT, capture_output=True, encoding="utf-8")
    return r.stdout if r.returncode == 0 else ""


def main(argv=None, connect=connect, sync=sync_store):
    if hasattr(sys.stdout, "reconfigure"):  # (a Czech note in a report broke the print on cp1252 consoles, #258)
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="list what would change, write nothing (not with --pull)")
    ap.add_argument("--reports", action="store_true", help="also upload reports/headless/*.json")
    ap.add_argument("--dirty", action="store_true", help="deploy with uncommitted changes (a test)")
    ap.add_argument("--target", help="the target in deploy.local.json (default: test, the top level)")
    ap.add_argument("--pull", "--pull-reviews", dest="pull", action="store_true",
                    help="only fetch the review verdicts, the feedback notes, the package submissions and the timetable "
                         "archive (every target unless --target), then exchange notes and timetables with the data store; "
                         "always live: the notes and submissions are moved off the host")
    ap.add_argument("--review-set", nargs="*", metavar="FILE",
                    help="only these review sets (default: the ones this branch changed) onto the test site, into its index")
    ap.add_argument("--viewer", action="store_true", help="only the asset viewer, into viewer/ on the target; nothing else is touched (#726)")
    ap.add_argument("--tag", help="release this tag in one command, from a checkout of it beside this one (#721)")
    ap.add_argument("--yes", action="store_true", help="with --tag: deploy after the dry run without asking")
    ap.add_argument("--no-data", action="store_true", help="with --tag: no data release on GitHub")
    args = ap.parse_args(argv)
    if (args.yes or args.no_data) and not args.tag:
        raise SystemExit("--yes and --no-data go with --tag")
    if args.pull and args.dry_run:
        raise SystemExit("--pull has no dry run: it moves the notes and the submissions off the hosts, so nothing was asked of them")
    config = CONFIG
    if not os.path.exists(config) and (args.viewer or args.review_set is not None or (args.tag and not args.pull)):
        config = DEPLOY_CHECKOUT_CONFIG
    if not os.path.exists(config):
        raise SystemExit(f"no {os.path.basename(CONFIG)}: see the usage at the top of tools/deploy.py")
    with open(config, encoding="utf-8") as fh:
        conf = json.load(fh)
    if args.viewer:
        if args.tag or args.pull or args.dirty or args.reports or args.review_set is not None:
            raise SystemExit("--viewer goes with --target and --dry-run alone")
        return viewer_up(target(conf, args.target), connect, args.dry_run)
    if args.review_set is not None:
        if args.target not in (None, "test"):
            raise SystemExit("--review-set goes to the test site only: the review tools are there")
        return review_set_up(conf, args.review_set, connect, args.dry_run)
    if args.pull:
        failed = []
        for name in [args.target] if args.target else ["test", *(conf.get("targets") or {})]:
            try:
                pull(target(conf, name), connect)
            except (ftplib.Error, OSError, SystemExit) as e:
                print(f"{name}: pulling failed: {e}")
                failed.append(name)
        sync()
        if failed:
            raise SystemExit(1)
        return
    if args.tag:
        if args.dirty or args.reports or args.dry_run:
            raise SystemExit("--tag deploys the tag's commit as it is: its own dry run comes first, and it asks")
        return release(args, conf)
    cfg = target(conf, args.target)
    public = bool(cfg.get("public"))
    if public and args.reports:
        raise SystemExit("--reports serves the checks' findings for review mode: not on a public target")
    commit = checks(args.dirty, public)
    if public and not tag(commit) and not args.dry_run:
        raise SystemExit(f"{commit[:7]} has no tag: a public target gets only a tagged commit "
                         "(git tag alpha-N, git push origin alpha-N), the version its testers name")
    if public and tag(commit) and unlisted(tag(commit)) and not args.dry_run:
        raise SystemExit(f"{tag(commit)} has no section, or a draft {DRAFT}, in {', '.join(unlisted(tag(commit)))}: "
                         "write what changed for its testers first (`## alpha-N (date)`, both languages, #931)")
    if public:  # (#721: a commit whose check runs did not all pass is no release)
        try:
            bad = unchecked(commit)
        except SystemExit as e:  # (GitHub not reached: a dry run says so and goes on)
            if not args.dry_run:
                raise
            bad = [str(e)]
        if bad:
            if not args.dry_run:
                raise SystemExit(f"{commit[:7]} has no passed check run: {'; '.join(bad)} "
                                 f"(https://github.com/{REPO}/commit/{commit}/checks)")
            print(f"note: {commit[:7]} has no passed check run ({'; '.join(bad)}): a deploy would stop here")
    local = site(commit, args.reports, public=public)
    hashes = {r: digest(v) for r, v in local.items()}
    ftp = Host(connect, cfg, password(cfg))
    try:
        remote = ftp.again("the manifest", lambda: remote_manifest(ftp))
        # (version.json changes every time; it goes up last, whatever else does. Planned with the rest, so
        # the manifest's entry for it is not taken for a file gone from the site: #207)
        up, gone = plan(hashes, remote)
        if not public:
            local, hashes, up, gone = keep_review_sets(ftp, local, hashes, remote, up, gone)
        up = [r for r in up if r != "version.json"]
        if any(map(is_pack, gone)):
            hashes, gone = keep_packs(ftp.again("version.json", lambda: fetch(ftp, "version.json")), hashes, remote, gone)
        size = sum(len(local[r]) if isinstance(local[r], bytes) else os.path.getsize(local[r]) for r in up)
        print(f"{cfg['name']} {commit[:7]}{' ' + tag(commit) if tag(commit) else ''}: {len(up)} files to upload ({size / 1e6:.1f} MB), {len(gone)} to delete, "
              f"{len(hashes) - 1 - len(up)} unchanged")
        if args.dry_run:
            for r in up:
                print("  up ", r)
            for r in gone:
                print("  del", r)
            return

        # (the host marked as updating before anything of the new build goes up, #1459: the old version with
        # "updating"; the new version.json, last, replaces it. Nothing to change: no mark. A deploy that stops leaves
        # it, and the next run that ends clears it: every deploy ends with its version.json)
        def mark(made):
            body = updating(ftp.again("version.json", lambda: fetch(ftp, "version.json")), commit)
            ftp.again("the update mark", lambda: upload(ftp, "version.json", body, made))
            print(f"  version.json: marked as updating to {commit[:7]}", flush=True)

        replace(ftp, local, hashes, remote, up + ["version.json"], gone, mark=mark)
    finally:
        try:
            ftp.quit()
        except (ftplib.Error, OSError, AttributeError):  # (AttributeError: again() closed it and found no new one)
            pass
    said = None
    if cfg.get("url") and public:
        bad = public_ok(cfg["url"], also=sorted(r.removesuffix(PACKED_SUFFIX) for r in local if is_pack(r)))
        said = "the page served, no review tools, notes unreadable" if not bad else "WRONG: " + "; ".join(bad)
        print(f"{cfg['url']}: {said}")
    elif cfg.get("url"):
        bad = None
        code = protected(cfg["url"])
        note = "protected" if code == 401 else "NOT PROTECTED: set a password in Plesk (Password-Protected Directories)" if code == 200 else ""
        said = f"version.json without a login answers {code} {note}".strip()
        print(f"{cfg['url']}: {said}")
    record_deploy(cfg, commit, local, up, size, gone, said)
    if cfg.get("url") and public and bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
