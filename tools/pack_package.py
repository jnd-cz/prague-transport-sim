# SPDX-License-Identifier: AGPL-3.0-or-later
"""A package's folder packed into the .zip a player installs (#726; docs/vehicles.md, Packages).

    python -P -E tools/pack_package.py FOLDER                       # <id>-<version>.zip, in the folder you stand in
    python -P -E tools/pack_package.py FOLDER --out FILE.zip        # or this file
    python -P -E tools/pack_package.py FOLDER --with OTHER.zip      # for a vehicle that is a package itself: checked beside it

FOLDER holds a `package.json` and its files, or several such folders (a bundle: one archive for all). The `package.json`
needs no sizes and no hashes: they are written here, into the archive; the folder stays as it is. Where it has no `files`,
every file of the folder goes in; where it lists some, those do, each with what its entry says besides (`fallback`,
`master`). What a system leaves in a folder and links are left out.

The archive is then checked by the game's own check, as an install does it (src/packages.js readZip and dryCheck, in a page
without a city): its fields, licence and author, the files' types, sizes and hashes, images and sounds decoded, a model
loaded and measured, slots, events and types against the vehicle it is for. What the check refuses is not packed, and what
stood at the archive's place stays. Nothing leaves this machine: the page may ask only this server and three.js's.

The same folder gives the same bytes. Exit code: 0 packed, 1 refused, 2 no package to pack.
"""
import argparse
import contextlib
import faulthandler
import functools
import hashlib
import http.server
import io
import json
import os
import re
import sys
import threading
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = json.loads((ROOT / "src" / "packageRules.json").read_text(encoding="utf-8"))
SYSTEM = re.compile(r"(^|/)(\.[^/]*|__MACOSX|Thumbs\.db|desktop\.ini)(/|$)", re.I)
THREE = "https://cdn.jsdelivr.net/npm/three@"
PAGE, PACK = "/__pack.html", "/__pack.zip"
LIMIT = 600  # s for the whole check: a page's promise has none of its own
CHECK = """async ([own, address]) => {
  const P = await import('/src/packages.js'), V = await import('/src/vehicles.js');
  await V.loadRegistry();
  try {
    const entries = await P.readZip(await (await fetch(address)).arrayBuffer());
    return (await P.dryCheck(entries, 'file')).filter((r) => !r.id || own.includes(r.id)).map(({ id, ok, problems, warnings, fit }) => ({ id, ok, problems, warnings, fit: fit ?? null }));
  } catch (e) { return [{ id: null, ok: false, problems: [String(e.message ?? e)], warnings: [], fit: null }]; }
}"""


class NoPackage(Exception):
    """There is nothing to pack, or its package.json cannot be read."""


def tree(folder, rules=RULES):
    """({path: file} of a folder, the paths left out), by name; links are not followed. Held to the archive's caps by the
    files' sizes, before anything is read."""
    out, left, total = {}, [], 0
    for base, dirs, names in os.walk(folder):
        dirs.sort()
        for name in list(dirs):
            path = Path(base, name)
            if path.is_symlink() or SYSTEM.search(name):
                left.append(path.relative_to(folder).as_posix() + "/")
                dirs.remove(name)
        for name in sorted(names):
            path = Path(base, name)
            rel = path.relative_to(folder).as_posix()
            if path.is_symlink() or not path.is_file() or SYSTEM.search(rel):
                left.append(rel)
                continue
            out[rel] = path
            total += path.stat().st_size
            if len(out) > rules["caps"]["entries"]:
                raise NoPackage(f"{folder} holds more than {rules['caps']['entries']} files")
            if total > rules["caps"]["archive"]:
                raise NoPackage(f"{folder} is over the {rules['caps']['archive'] // 2**20} MB an archive may unpack to")
    return dict(sorted(out.items())), left


def listed(manifest, files):
    """The manifest with every file's size and hash: the files it lists, or all of them. `files`: {path: bytes}."""
    asked = manifest.get("files")
    if asked is None:
        asked = [{"path": p} for p in files if p != "package.json"]
    if not isinstance(asked, list) or not all(isinstance(f, dict) and isinstance(f.get("path"), str) for f in asked):
        raise NoPackage('package.json: `files` is no list of { "path": … }; leave it out and every file of the folder goes in')
    missing = [f["path"] for f in asked if f["path"] not in files]
    if missing:
        raise NoPackage(f"package.json lists {', '.join(missing)}, which the folder does not have")
    done = [{"path": f["path"], "bytes": len(files[f["path"]]), "sha256": hashlib.sha256(files[f["path"]]).hexdigest(),
             **{k: v for k, v in f.items() if k not in ("path", "bytes", "sha256")}} for f in asked]
    return {**manifest, "files": done}


def packages(folder):
    """([(the package's folder in the archive, its manifest, {path: bytes})], what was left out). As src/packages.js unpack
    has them: every package.json and the files under it, but for those of a package further in."""
    files, left = tree(folder)
    roots = sorted((p[:-len("package.json")] for p in files if p.rsplit("/", 1)[-1] == "package.json"), key=lambda r: (-len(r), r))
    if not roots:
        raise NoPackage(f"no package.json in {folder}")
    out, of = [], {p: next((r for r in roots if p.startswith(r)), None) for p in files}
    left += [p for p, r in of.items() if r is None]
    for root in sorted(roots):
        own = {p[len(root):]: files[p].read_bytes() for p, r in of.items() if r == root}
        try:
            manifest = json.loads(own["package.json"].decode("utf-8-sig"))
        except ValueError as e:
            raise NoPackage(f"{root}package.json is not JSON: {e}") from None
        if not isinstance(manifest, dict):
            raise NoPackage(f"{root}package.json is not an object")
        manifest = listed(manifest, own)
        names = [f["path"] for f in manifest["files"]]
        left += [root + p for p in own if p not in names and p != "package.json"]
        out.append((root, manifest, {p: own[p] for p in names}))
    return out, left


def archive(packed, stored=False):
    """The .zip of packages(), the same bytes for the same files (no dates; `stored`: whatever zlib is there)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for root, manifest, files in packed:
            for path, data in {"package.json": (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode(), **files}.items():
                info = zipfile.ZipInfo(root + path)  # (its date: 1980)
                info.compress_type, info.external_attr, info.create_system = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED, 0o644 << 16, 3
                z.writestr(info, data)
    return buf.getvalue()


def with_others(data, others):
    """The archive with the packages of other .zips beside its own, for the check alone."""
    if not others:
        return data
    buf = io.BytesIO(data)
    with zipfile.ZipFile(buf, "a") as z:
        for i, other in enumerate(others):
            try:
                with zipfile.ZipFile(other) as o:
                    if sum(f.file_size for f in o.infolist()) > RULES["caps"]["archive"]:  # (before anything is unpacked, as the game)
                        raise NoPackage(f"--with {other}: it unpacks to more than an archive may")
                    for name in o.namelist():
                        z.writestr(f"with-{i}/{name}", o.read(name))
            except (OSError, zipfile.BadZipFile) as e:
                raise NoPackage(f"--with {other}: {e}") from None
    return buf.getvalue()


class Handler(http.server.SimpleHTTPRequestHandler):
    pack = b""

    def do_GET(self):
        path = self.path.split("?")[0]
        if path not in (PAGE, PACK):
            return super().do_GET()
        body = self.pack
        if path == PAGE:
            imap = re.search(r'<script type="importmap">.*?</script>', (ROOT / "index.html").read_text(encoding="utf-8"), re.S)[0]
            body = f'<!doctype html><meta charset="utf-8"><title>packages</title>{imap}'.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8" if path == PAGE else "application/zip")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class Server(http.server.ThreadingHTTPServer):
    request_queue_size = 128  # (the modules are asked for all at once)


@contextlib.contextmanager
def bare_page():
    """(a page with the game's modules at hand and no city, serve(bytes) -> their address). It reaches this server and
    three.js's alone."""
    from playwright.sync_api import sync_playwright
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import gpu
    handler = type("Pack", (Handler,), {})

    def serve(data):
        handler.pack = data
        return PACK
    with Server(("127.0.0.1", 0), functools.partial(handler, directory=str(ROOT))) as server, sync_playwright() as p:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        origin = f"http://127.0.0.1:{server.server_port}"
        browser = gpu.launch(p, quiet=True)[0]
        page = browser.new_page()
        page.set_default_timeout(120_000)
        page.route(lambda url: not url.startswith((origin + "/", THREE, "blob:", "data:")), lambda route: route.abort())
        page.goto(origin + PAGE)
        try:
            yield page, serve
        finally:
            browser.close()
            server.shutdown()


def check(data, ids):
    """What the game's check says of the archive's packages `ids`: [{ id, ok, problems, warnings, fit }]."""
    faulthandler.dump_traceback_later(LIMIT, exit=True)
    try:
        with bare_page() as (page, serve):
            return page.evaluate(CHECK, [ids, serve(data)])
    finally:
        faulthandler.cancel_dump_traceback_later()


def shown(text):
    """A text of the package's for a terminal: no control characters."""
    return re.sub(r"[\x00-\x1f\x7f-\x9f]+", " ", str(text))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--out", type=Path, help="the archive to write (<id>-<version>.zip here without it)")
    ap.add_argument("--with", dest="others", type=Path, action="append", default=[], metavar="OTHER.zip",
                    help="a package this one needs, for the check: not packed")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        if not args.folder.is_dir():
            raise NoPackage(f"no folder {args.folder}")
        folder = args.folder.resolve()
        packed, left = packages(folder)
        data = archive(packed)
        reports = check(with_others(data, args.others), [m.get("id") for _, m, _ in packed])
    except NoPackage as e:
        print(f"not packed: {shown(e)}")
        return 2
    for path in left:
        print(f"left out: {shown(path)}")
    for r in reports:
        print(f"{'ok     ' if r['ok'] else 'REFUSED'} {shown(r['id'] or folder.name)}")
        for text in r["problems"]:
            print(f"        {shown(text)}")
        for text in r["warnings"]:
            print(f"        (worth knowing: {shown(text)})")
        if r["ok"] and str(r["id"]).startswith("author."):
            print("        (worth knowing: its id still begins with the template's \"author.\": put your own name there)")
    if len(reports) < len(packed) or not all(r["ok"] for r in reports):
        print("not packed: the game would refuse it")
        return 1
    first = packed[0][1]
    out = args.out or Path(f"{first['id']}-{first['version']}.zip" if len(packed) == 1 else f"{folder.name}.zip")
    part = out.with_name(out.name + ".part")
    part.write_bytes(data)
    os.replace(part, out)
    print(f"packed: {out}, {len(data):,} bytes, {len(packed)} package{'s' if len(packed) > 1 else ''}, sha256 {hashlib.sha256(data).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
