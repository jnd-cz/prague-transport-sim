# SPDX-License-Identifier: AGPL-3.0-or-later
"""The built data of an alpha tag as a public release, downloadable without a login (#721):
    python -I tools/data_release.py build [--tag alpha-N] [--root CHECKOUT] [--out DIR]   # the release's files, here
    python -I tools/data_release.py upload --tag alpha-N [--root CHECKOUT] [--out DIR]    # onto GitHub's release of the tag
    python -I tools/data_release.py notice [--root CHECKOUT]   # print the LICENCES.md of the checkout's data/

A release is these files (DIR, default reports/data-release/<tag>/ in the checkout):
- data-<tag>.zip (data-<tag>-1.zip, -2 … where the data passes PART bytes): every file data/MANIFEST.json names, as
  data/NAME, and data/LICENCES.md: unpacked into a clone at the tag, it is that clone's data/;
- MANIFEST.json: the tag's data/MANIFEST.json, byte for byte;
- LICENCES.md: the licence (ODbL 1.0), every source's credit and what changed them (tools/sources.py notice);
- release.json: the tag, its commit, the manifest's sha256, and per archive its size, sha256 and files (name: sha256).
  `python -I tools/snapshot.py data-fetch --release TAG` reads it (snapshot.Release) and checks every file it takes.

`build` refuses data/ that differs from its manifest, a manifest that is not the tag's, and a file whose provenance
names a source whose built data may not be published, or not yet (sources.unpublishable: its licence waits for the
maintainer's answer). The zips are the same bytes for the same data (entries sorted, one fixed time). `upload` creates
the tag's GitHub release if there is none (a pre-release; its notes say how to fetch the data, then the tag's
changelog sections) and puts the files on it with `gh`: a public step, on the maintainer's word, as
`tools/deploy.py --tag` takes it after a deploy.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import snapshot  # noqa: E402  (it reconfigures stdout as it is imported)
import sources  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "jnd-cz/prague-transport-sim"
PART = 1_800_000_000  # bytes of data an archive holds at most (GitHub takes an asset under 2 GiB; deflate only shrinks it)
NOTICE = snapshot.DATA_NOTICE
INDEX = "release.json"
WHEN = (1980, 1, 1, 0, 0, 0)  # (every entry's time: the same data, the same zip)


def git(root, *a):
    return subprocess.run(["git", *a], cwd=root, capture_output=True, encoding="utf-8").stdout.strip()


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def manifest(root):
    path = os.path.join(root, "data", "MANIFEST.json")
    if not os.path.exists(path):
        raise SystemExit(f"no {path}")
    with open(path, "rb") as fh:
        raw = fh.read()
    return json.loads(raw), raw


def provenances(root, names):
    """{file: its provenance or None}: the JSON files' own block (the tiles' binary files and a few others have none
    yet, #716)."""
    out = {}
    for n in names:
        p = None
        if n.endswith(".json"):
            try:
                with open(os.path.join(root, "data", n), encoding="utf-8") as fh:
                    d = json.load(fh)
                p = d.get("provenance") if isinstance(d, dict) else None
            except (OSError, ValueError):
                p = None
        out[n] = p if isinstance(p, dict) else None
    return out


def notice(root=ROOT, tag=None, counts=True):
    """The LICENCES.md of the checkout's data/ (`counts`: read every file's provenance for which sources it names)."""
    man, _ = manifest(root)
    provs = provenances(root, sorted(man["files"])) if counts else {}
    return sources.notice(provs, tag, man)


def parts(names, sizes, part=PART):
    """The manifest's files in archives of at most `part` bytes each (a bigger file alone), in name order."""
    out, cur, n = [], [], 0
    for f in sorted(names):
        if cur and n + sizes[f] > part:
            out.append(cur)
            cur, n = [], 0
        cur.append(f)
        n += sizes[f]
    return out + ([cur] if cur else [])


def write_zip(path, root, names, text):
    """A zip of data/NAME for each name and data/LICENCES.md, written whole (a .part first)."""
    tmp = path + ".part"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9, allowZip64=True) as z:
        for n in sorted(names) + [snapshot.DATA_NOTICE]:
            info = zipfile.ZipInfo(f"data/{n}", WHEN)
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            if n == snapshot.DATA_NOTICE:
                z.writestr(info, text.encode("utf-8"))
                continue
            src = os.path.join(root, "data", n)
            info.file_size = os.path.getsize(src)
            with open(src, "rb") as a, z.open(info, "w", force_zip64=True) as b:
                for chunk in iter(lambda: a.read(1 << 20), b""):
                    b.write(chunk)
    os.replace(tmp, path)


def build(root=ROOT, tag=None, out=None, part=PART):
    """The release's files in `out`; returns release.json's content. Stops on data that may not go out as it is."""
    tag = tag or snapshot.head_tag(root)
    if not tag:
        raise SystemExit("name the release's tag (--tag alpha-N): HEAD has none")
    man, raw = manifest(root)
    at_tag = git(root, "show", f"{tag}:data/MANIFEST.json")
    if not at_tag:
        raise SystemExit(f"no tag {tag} with a data/MANIFEST.json in {root} (git fetch --tags)")
    if json.loads(at_tag) != man:
        raise SystemExit(f"{root}'s data/MANIFEST.json is not {tag}'s: build the release in a checkout of the tag "
                         f"(git worktree add --detach ../tg-{tag} {tag}, then snapshot.py data-fetch there)")
    diff = [(k, f) for k, f in snapshot.data_diff(root) if k != "new"]
    if diff:
        raise SystemExit(f"data/ differs from its manifest ({len(diff)} files, e.g. {diff[0][0]} data/{diff[0][1]}): "
                         "python -I tools/snapshot.py data-fetch")
    names = sorted(man["files"])
    provs = provenances(root, names)
    if bad := sources.unpublishable(provs):
        raise SystemExit(f"{tag}'s data may not be published yet: "
                         + "; ".join(f"{s} ({why}; named by {sum(s in (p or {}).get('sources', {}) for p in provs.values())} files)"
                                     for s, why in bad))
    text = sources.notice(provs, tag, man)
    out = out or os.path.join(root, "reports", "data-release", tag)
    os.makedirs(out, exist_ok=True)
    groups = parts(names, {f: man["files"][f]["size"] for f in names}, part)
    archives = []
    for i, g in enumerate(groups, 1):
        name = f"data-{tag}.zip" if len(groups) == 1 else f"data-{tag}-{i}.zip"
        path = os.path.join(out, name)
        print(f"{name}: {len(g)} files, {sum(man['files'][f]['size'] for f in g) / 1e6:.0f} MB ...", flush=True)
        write_zip(path, root, g, text)
        archives.append({"name": name, "size": os.path.getsize(path), "sha256": sha256(path),
                         "files": {f: man["files"][f]["sha256"] for f in g}})
        print(f"  {archives[-1]['size'] / 1e6:.0f} MB", flush=True)
    index = {"tag": tag, "commit": git(root, "rev-parse", f"{tag}^{{commit}}"),
             "data": {k: man[k] for k in ("snapshot", "built_at_commit", "published", "note") if k in man},
             "manifest": hashlib.sha256(raw).hexdigest(), "licence": "ODbL-1.0", "notice": NOTICE,
             "archives": archives}
    for name, body in ((NOTICE, text.encode("utf-8")), ("MANIFEST.json", raw),
                       (INDEX, (json.dumps(index, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))):
        with open(os.path.join(out, name + ".part"), "wb") as fh:
            fh.write(body)
        os.replace(os.path.join(out, name + ".part"), os.path.join(out, name))
    keep = {NOTICE, "MANIFEST.json", INDEX, *(a["name"] for a in archives)}
    for f in os.listdir(out):  # (an older build's archives of this tag)
        if f not in keep and f.startswith("data-") and f.endswith(".zip"):
            os.remove(os.path.join(out, f))
    print(f"{tag}: {len(names)} files in {len(archives)} archives, {sum(a['size'] for a in archives) / 1e6:.0f} MB, in {out}")
    return index


def section(text, tag):
    """The changelog's section of the tag (its heading's line on), or ''."""
    out, on = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            on = line[3:].split(" ")[0] == tag
        elif line.startswith("<!--"):
            continue
        if on:
            out.append(line)
    return "\n".join(out).strip()


def notes(root, tag, index):
    sizes = ", ".join(f"{a['name']} ({a['size'] / 1e6:.0f} MB)" for a in index["archives"])
    head = [f"The built game data of {tag}, under the Open Database License 1.0: {sizes}, with its MANIFEST.json and "
            f"{NOTICE} (the sources' credits). In a clone at the tag: `python -I tools/snapshot.py data-fetch --release "
            f"{tag}`, or unpack the zip in the clone's folder. DEVELOPING.md, From a clone without the store.", ""]
    for name in ("CHANGELOG.en.md", "CHANGELOG.md"):
        s = section(git(root, "show", f"{tag}:{name}"), tag)
        if s:
            head += [s, ""]
    return "\n".join(head)


def upload(root=ROOT, tag=None, out=None, run=subprocess.run):
    """The built release's files onto GitHub's release of the tag (created if missing), checked back by name and size."""
    out = out or os.path.join(root, "reports", "data-release", tag)
    with open(os.path.join(out, INDEX), encoding="utf-8") as fh:
        index = json.load(fh)
    if index["tag"] != tag:
        raise SystemExit(f"{out} holds the release of {index['tag']}, not {tag}")
    files = [NOTICE, "MANIFEST.json", INDEX] + [a["name"] for a in index["archives"]]
    for a in index["archives"]:
        p = os.path.join(out, a["name"])
        if not os.path.exists(p) or os.path.getsize(p) != a["size"] or sha256(p) != a["sha256"]:
            raise SystemExit(f"{p} is not the archive release.json names: build again")

    def gh(*a, ok=False):
        r = run(["gh", *a, "--repo", REPO], cwd=root, capture_output=True, encoding="utf-8")
        if r.returncode and not ok:
            raise SystemExit(f"gh {a[0]} {a[1]}: {(r.stderr or r.stdout or '').strip()[:400]}")
        return r
    if gh("release", "view", tag, "--json", "tagName", ok=True).returncode:
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as fh:
            fh.write(notes(root, tag, index))
        try:
            gh("release", "create", tag, "--verify-tag", "--prerelease", "--title", tag, "--notes-file", fh.name)
        finally:
            os.remove(fh.name)
        print(f"release {tag} created")
    print(f"uploading {len(files)} files ...", flush=True)
    gh("release", "upload", tag, *[os.path.join(out, f) for f in files], "--clobber")
    there = {a["name"]: a["size"] for a in json.loads(gh("release", "view", tag, "--json", "assets").stdout or "{}").get("assets", [])}
    lost = [f for f in files if there.get(f) != os.path.getsize(os.path.join(out, f))]
    if lost:
        raise SystemExit(f"the release {tag} lacks or has other sizes of: {', '.join(lost)}; run the upload again")
    print(f"https://github.com/{REPO}/releases/tag/{tag}: {len(files)} files")


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("build", "upload", "notice"))
    ap.add_argument("--tag", help="the alpha tag (default: the tag at HEAD)")
    ap.add_argument("--root", default=ROOT, help="the checkout of the tag (default this one)")
    ap.add_argument("--out", help="the release's folder (default reports/data-release/TAG in the checkout)")
    a = ap.parse_args(argv)
    root = os.path.abspath(a.root)
    if a.cmd == "notice":
        print(notice(root, a.tag), end="")
    elif a.cmd == "build":
        build(root, a.tag, a.out)
    else:
        if not a.tag:
            raise SystemExit("name the release's tag: --tag alpha-N")
        upload(root, a.tag, a.out)


if __name__ == "__main__":
    main()
