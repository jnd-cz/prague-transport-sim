# SPDX-License-Identifier: AGPL-3.0-or-later
"""Read-only checks of public release metadata, clean data restore and bilingual menus with timetable days (#1385).

    python -P -E tools/release_probe.py alpha-N [--restore] [--site https://sim.8b.cz/]
"""
import argparse
import faulthandler
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import quote, urljoin

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_release  # noqa: E402
import snapshot  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


class WindowsRelease(snapshot.Release):
    """Use the Windows system curl with Schannel for hosts whose chain Python cannot build (#721)."""
    def get(self, name, dst=None):
        if sys.platform != "win32" or not self.base.startswith("https://"):
            raise ValueError("--windows-trust needs Windows and HTTPS")
        curl = Path(os.environ["SystemRoot"]) / "System32" / "curl.exe"
        # Ignore local curl configuration. Only HTTPS redirects, with ordinary certificate validation.
        command = [str(curl), "--disable", "--fail", "--silent", "--show-error", "--location",
                   "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "30",
                   "--max-time", "900", self.base + quote(name)]
        if dst is None:
            return subprocess.check_output(command, timeout=920)
        with open(dst, "wb") as stream:
            subprocess.run(command, stdout=stream, timeout=920, check=True)


def tagged(commit, name):
    return subprocess.check_output(["git", "show", f"{commit}:{name}"], cwd=ROOT, timeout=30)


def verify(release, tag, commit, manifest, restore=False):
    """Only paths in the tagged manifest can receive data. No cache or checkout data is used."""
    index = release.index()
    if (index["tag"], index["commit"]) != (tag, commit):
        raise ValueError("release tag or commit differs")
    if index["manifest"] != hashlib.sha256(manifest).hexdigest() or release.get("MANIFEST.json") != manifest:
        raise ValueError("manifest hash or bytes differ from tag")
    if b"ODbL" not in release.get("LICENCES.md"):
        raise ValueError("missing ODbL notice")
    files = json.loads(manifest)["files"]
    listed = {}
    seen = set()
    for part in index["archives"]:
        name = part["name"]
        if not re.fullmatch(rf"data-{re.escape(tag)}(-[0-9]+)?\.zip", name) or name in seen:
            raise ValueError(f"invalid or duplicate archive name {name}")
        seen.add(name)
        if not part["files"] or listed.keys() & part["files"].keys():
            raise ValueError(f"empty or repeated archive contents in {name}")
        listed.update(part["files"])
    if not files or listed != {n: v["sha256"] for n, v in files.items()}:
        raise ValueError("release file list or hashes differ from tagged manifest")
    print(f"{tag} at {commit[:8]}: metadata for {len(files)} files in {len(seen)} archive(s)", flush=True)
    if not restore:
        return
    with tempfile.TemporaryDirectory(dir=ROOT / "reports") as directory:
        root = Path(directory)
        items = []
        for name, info in files.items():
            dest = (root / name).resolve()
            if not dest.is_relative_to(root) or not re.fullmatch("[0-9a-f]{64}", info["sha256"]):
                raise ValueError(f"invalid tagged manifest entry {name}")
            items.append((info["sha256"], str(dest)))
        release.download("builds", items, cache=None)
        for digest, path in items:
            if snapshot.sha256(path) != digest:
                raise ValueError(f"restored file differs: {path}")
    print(f"Restored and verified {len(items)} files without the data cache")


TIMETABLE = """async () => {
    const {archiveIndex} = await import('./src/timetables.js');
    const {readNetwork, readTimetable, packDay, packDays} = await import('./src/timetablePack.js');
    const {pack, versions} = await archiveIndex();
    if (!pack || !versions.length) throw Error('Missing timetable archive');
    async function get(name) {
        const response = await fetch(pack.archive + name);
        if (!response.ok) throw Error(name + ' HTTP ' + response.status);
        return response.arrayBuffer();
    }
    const net = await readNetwork(await get(pack.network)), tt = await readTimetable(await get(pack.name));
    const range = packDays(tt);
    if (range.start !== pack.start || range.end !== pack.end) throw Error('Index and timetable dates differ');
    const days = [], today = new Date().toLocaleDateString('sv-SE', {timeZone: 'Europe/Prague'});
    for (let n = 0; n < 14; n++) {
        const day = new Date(today + 'T00:00:00Z');
        day.setUTCDate(day.getUTCDate() + n);
        const date = day.toISOString().slice(0, 10), result = packDay(net, tt, date);
        if (result.date !== date || !result.runs.length || !result.trips.length) throw Error('Empty day ' + date);
        days.push(date);
    }
    return days;
}"""


def menu(browser, site, locale, tag, title):
    import menu_ui
    context = browser.new_context(viewport={"width": 1280, "height": 800}, locale=locale)
    try:
        page = context.new_page()
        errors, optional, console = [], [], []

        def response(r):
            if r.status < 400:
                return
            path = r.url.split("?")[0]
            if r.status == 404 and path == urljoin(site, "reviews.html") and r.request.method == "HEAD":
                optional.append(path)
            else:
                errors.append(f"{r.status} {path}")

        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("response", response)
        page.on("console", lambda m: console.append((m.text, m.location.get("url", "").split("?")[0]))
                if m.type == "error" else None)
        page.goto(site, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_selector("#btnHelp:visible", timeout=160000)
        menu_ui.reveal(page, "#btnNews")
        page.wait_for_function("tag => document.getElementById('attrib').textContent.includes(tag)", arg=tag)
        menu_ui.click(page, "#btnNews")
        heading = page.locator("#helpBody h2").first.inner_text()
        if heading != title:
            raise ValueError(f"{locale}: first news heading {heading!r}, expected {title!r}")
        if locale == "cs-CZ":
            days = page.evaluate(TIMETABLE)
            print(f"Decoded {len(days)} timetable days, {days[0]} to {days[-1]}")
        for message, source in console:
            if source in optional and message.startswith("Failed to load resource: the server responded with a status of 404"):
                optional.remove(source)
            else:
                errors.append(message)
        if errors:
            raise ValueError(f"{locale}: {errors[:5]}")
        print(locale, heading)
    finally:
        context.close()


def live(site, tag, commit, transport):
    from playwright.sync_api import sync_playwright
    import gpu
    import headless
    base = transport(site, tag)
    version = json.loads(base.get("version.json"))
    if (version["tag"], version["commit"]) != (tag, commit):
        raise ValueError("live version differs from the tag")
    if b"ODbL" not in base.get("data/LICENCES.md"):
        raise ValueError("missing live ODbL notice")
    with sync_playwright() as pw:
        browser = gpu.in_english(pw.chromium.launch(headless=True, args=headless.ARGS))
        try:
            for locale, path in (("cs-CZ", "CHANGELOG.md"), ("en-US", "CHANGELOG.en.md")):
                news = data_release.section(tagged(commit, path).decode("utf-8"), tag)
                if not news:
                    raise ValueError(f"{path} lacks {tag}")
                menu(browser, base.base, locale, tag, news.splitlines()[0].removeprefix("## "))
        finally:
            browser.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tag")
    ap.add_argument("--restore", action="store_true", help="restore built files into an empty temporary folder")
    ap.add_argument("--site", help="also check the public deployment, both menus and 14 days from today in Prague")
    ap.add_argument("--from", dest="base", help="release folder URL instead of GitHub")
    ap.add_argument("--windows-trust", action="store_true", help="use Windows system curl with native certificate validation")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"alpha-[0-9]+", a.tag):
        ap.error("expected alpha-N")
    commit = data_release.git(ROOT, "rev-parse", "--verify", f"refs/tags/{a.tag}^{{commit}}")
    if not commit:
        ap.error(f"missing local tag {a.tag}")
    transport = WindowsRelease if a.windows_trust else snapshot.Release
    release = transport(a.base or snapshot.RELEASES.format(tag=a.tag), a.tag)
    if a.restore:
        (ROOT / "reports").mkdir(exist_ok=True)
    verify(release, a.tag, commit, tagged(commit, "data/MANIFEST.json"), a.restore)
    if a.site:
        faulthandler.dump_traceback_later(600, exit=True)
        try:
            live(a.site, a.tag, commit, transport)
        finally:
            faulthandler.cancel_dump_traceback_later()


if __name__ == "__main__":
    main()
