# SPDX-License-Identifier: AGPL-3.0-or-later
"""Local test_all.py results and exact-input recovery (#1385). One atomic journal per invocation."""
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

from atomic import replacing

# osm_local.base_id writes this memo on first use, including during tests (#1208).
OSM = "raw/osm/praha.osm.pbf"
SCHEMA = 1
ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "reports" / "check-runs"


def browser_identity():
    """Ask the same Playwright installation as the page tests, inside their exclusive turn."""
    try:
        cmd = [sys.executable, "-P", "-E", "-X", "utf8", "tools/gpu.py", "--identity"]
        out = subprocess.check_output(cmd, cwd=ROOT, text=True, timeout=30)
        return json.loads(out.strip().splitlines()[-1])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError) as exc:
        print(f"Browser reuse disabled: {exc}", flush=True)
        return None


def inventory(root):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, stderr=subprocess.PIPE)

    names = {os.fsdecode(p) for p in git("ls-files", "-co", "--exclude-standard", "-z").split(b"\0") if p}
    for folder in ("data", "raw"):
        names.update(p.relative_to(root).as_posix() for p in (root / folder).rglob("*") if p.is_file())
    if OSM in names:
        names.discard(OSM + ".sha256")
    names = sorted(names)
    stamp = hashlib.sha256(git("rev-parse", "HEAD"))
    for name in names:
        stamp.update(os.fsencode(name) + b"\0")
        try:
            st = (root / name).stat()
            stamp.update(str((st.st_size, st.st_mtime_ns, st.st_ino)).encode())
        except FileNotFoundError:
            stamp.update(b"missing")
    return names, stamp.hexdigest()


def check_memo(root, info):
    """The memo may come and go, but may never supply a different extract ID for reuse."""
    if "osm_id" not in info:
        return
    try:
        memo = (root / (OSM + ".sha256")).read_bytes().strip()
    except FileNotFoundError:
        return
    if memo != info["osm_id"].encode():
        raise OSError(f"{OSM}.sha256 does not match the extract")


# Only a digest crosses the process boundary. INI values can contain local paths and secrets.
PHP_PROBE = r"""
$files = [];
if ($main = php_ini_loaded_file()) $files[] = $main;
if ($scan = php_ini_scanned_files()) {
    foreach (explode(",\n", trim($scan)) as $path) $files[] = $path;
}
$hashes = [];
foreach (array_merge([PHP_BINARY], $files) as $path) {
    $digest = hash_file('sha256', $path);
    if ($digest === false) exit(1);
    $hashes[] = [$path, $digest];
}
$modules = [];
foreach (get_loaded_extensions() as $name) $modules[$name] = phpversion($name);
$ini = ini_get_all(null, false);
if ($ini === false) exit(1);
echo hash('sha256', serialize([PHP_VERSION, $hashes, $modules, get_loaded_extensions(true), $ini]));
"""


def php_identity(exe):
    """Fingerprint the CLI that runs the host-side fixtures, including external INI files."""
    if not exe:
        return None
    probe = subprocess.run([exe, "-r", PHP_PROBE], capture_output=True, timeout=10)
    if (probe.returncode or probe.stderr or len(probe.stdout) != 64
            or any(c not in b"0123456789abcdef" for c in probe.stdout)):
        raise OSError("PHP runtime probe failed")
    return probe.stdout.decode("ascii")


def inputs(root=ROOT, timeout=900, *, uncached=False):
    """Fingerprint actual source and data bytes, including dirty and untracked files. Fail closed outside Git."""
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, stderr=subprocess.PIPE)

    info = {"timeout": timeout, "platform": platform.platform(), "python": sys.version, "executable": sys.executable,
            "php": shutil.which("php"), "git": shutil.which("git"), "path": os.environ.get("PATH", "")}
    try:
        for exe in ("php", "git"):
            if info[exe]:
                info[exe + "_mtime"] = Path(info[exe]).stat().st_mtime_ns
        info["commit"] = git("rev-parse", "HEAD").decode().strip()
        names, info["stamp"] = inventory(root)
        info["packages"] = subprocess.check_output(
            [sys.executable, "-P", "-E", "-c",
             "import importlib.metadata as m; print(sorted((str(d.name),d.version) for d in m.distributions()))"],
            text=True, timeout=30).strip()
        if uncached:
            # The edit loop still detects changes during a run. A stat stamp is never a reuse key.
            info.pop("path")
            return None, dict(info, uncached=True)
        info["php_runtime"] = php_identity(info["php"])
        h = hashlib.sha256()
        for name in names:
            path = root / name
            h.update(os.fsencode(name) + b"\0")
            if not path.exists():
                h.update(b"missing")
                continue
            with path.open("rb") as f:
                digest = hashlib.file_digest(f, "sha256")
            h.update(digest.digest())
            if name == OSM:
                st = path.stat()
                info["osm_id"] = f"{st.st_size}:{int(st.st_mtime)} {digest.hexdigest()[:16]}"
                check_memo(root, info)
        info["tree"] = h.hexdigest()
        # A local digest instead of putting environment values or user paths in reports.
        info["environment"] = hashlib.sha256(json.dumps(sorted(
            (k, v) for k, v in os.environ.items() if (k == "TEST_LINES" or k.startswith(("TRAM_", "PLAYWRIGHT_", "GIT_CONFIG_")))
            and not k.startswith("TRAM_HEAVY_"))).encode()).hexdigest()
        key = hashlib.sha256(json.dumps(info, sort_keys=True).encode()).hexdigest()
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"Result reuse disabled: cannot verify inputs ({exc})", flush=True)
        key = None
    info.pop("path")
    return key, info


def history(folder=FOLDER):
    for path in sorted(folder.glob("*.json"), reverse=True):
        try:
            item = json.loads(path.read_bytes())
            if (isinstance(item, dict) and item.get("schema") == SCHEMA and item.get("id") == path.stem
                    and isinstance(item.get("tests"), dict)
                    and all(isinstance(t, dict) and isinstance(t.get("args"), list)
                            and all(isinstance(arg, str) for arg in t["args"]) for t in item["tests"].values())):
                yield item
            else:
                yield {}  # never fall through an invalid newer record to an old success
        except (ValueError, OSError):
            yield {}


def durations(folder=FOLDER):
    latest = {}
    for run in history(folder):
        for name, result in run.get("tests", {}).items():
            if result.get("status") in ("passed", "failed", "timeout") and isinstance(result.get("seconds"), (int, float)):
                latest.setdefault((name, tuple(result.get("args", []))), result["seconds"])
    return latest


def failures(scope, folder=FOLDER):
    for run in history(folder):
        if not run:
            break
        if run.get("scope") == scope and not run.get("partial"):
            return {name for name, t in run["tests"].items() if t.get("status") in
                    ("failed", "timeout", "running", "interrupted", "infrastructure")}
    raise ValueError("no prior run for this selection. Repeat the original mode and filters with --failed")


def reusable(key, cases, folder=FOLDER, *, ignore=None, pages=(), browser=None):
    """Only the newest observation per exact invocation counts, even when it failed."""
    if not key:
        return {}
    left = set(cases)
    keep = {}
    for run in history(folder):
        if not run or not left:
            break
        if run.get("id") == ignore:
            continue
        if not run.get("key"):
            # Never revive an older success over a newer unverified observation, even after an interruption.
            left.difference_update(name for name, result in run["tests"].items()
                                   if result.get("status") != "omitted" and result.get("args") == cases.get(name))
            continue
        if run.get("key") != key:
            continue
        for name in left.intersection(run["tests"]):
            t = run["tests"][name]
            if t.get("args") != cases[name] or t.get("status") == "omitted":
                continue
            left.remove(name)
            if name in pages and (not browser or browser != t.get("browser")):
                continue
            if t.get("status") == "passed" and t.get("exit") == 0 and not t.get("skips", True):
                keep[name] = run["id"]
    return keep


class Journal:
    made = 0  # (the last one's time: two of one tick of the clock, up to 15.6 ms on Windows, had one file, #735)

    def __init__(self, scope, cases, key, info, partial=False, folder=FOLDER):
        folder.mkdir(parents=True, exist_ok=True)
        Journal.made = max(time.time_ns(), Journal.made + 1)
        uid = f"{Journal.made}-{os.getpid()}"
        self.path = folder / (uid + ".json")
        self.data = dict(schema=SCHEMA, id=uid, scope=scope, key=key, inputs=info, partial=partial,
                         complete=False, queue={}, tests={name: dict(status="pending", args=args)
                                                          for name, args in cases.items()})
        self.save()

    def save(self):
        with replacing(self.path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False)

    def update(self, name, status, **fields):
        self.data["tests"][name].update(status=status, **fields)
        self.save()

    def check_checkout(self):
        if not self.data["key"] and not self.data["inputs"].get("uncached"):
            return
        try:
            info = self.data["inputs"]
            check_memo(ROOT, info)
            if "php_runtime" in info and php_identity(shutil.which("php")) != info["php_runtime"]:
                raise OSError("PHP runtime changed")
            if inventory(ROOT)[1] == info["stamp"]:
                return
        except (OSError, subprocess.SubprocessError):
            pass
        self.data["key"] = None
        self.save()
        raise SystemExit("INCOMPLETE: inputs changed during this run. Recheck the diff and run again.")

    def finish(self):
        self.data["complete"] = all(r["status"] not in ("pending", "running", "interrupted")
                                    for r in self.data["tests"].values())
        self.save()
