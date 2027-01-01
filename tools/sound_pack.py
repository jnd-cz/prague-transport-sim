# SPDX-License-Identifier: AGPL-3.0-or-later
"""A shipped sound pack's playback files as one file a format (#1682; docs/vehicles.md, Sound packs).

    python -I tools/sound_pack.py assets/<id>               # its .ogg and .mp3 files into sounds.ogg.pack and sounds.mp3.pack
    python -I tools/sound_pack.py assets/<id> --check       # the packs against the manifest; exit 1 on a difference
    python -I tools/sound_pack.py assets/<id> --split DIR   # every clip as a file again, to listen to or to edit

A pack is the clips one after another as they are, each a whole Ogg Opus or MP3 file. The manifest (sounds.json) names it
under `packs` (`path`, `bytes`, `sha256`), and a clip's entry in `files` says where it begins there (`at`; `bytes` is its
length, `sha256` its own hash). The page asks for the Ogg pack alone, and for the MP3 pack where a browser cannot decode
Opus (src/audio.js usePack). The masters stay files of their own. tools/sound_encode.py keeps a packed folder packed.
A package (package.json) is not packed so: a player installs it from one .zip.
"""
import argparse
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (python -P leaves it out)
from atomic import replacing  # noqa: E402

MANIFEST = "sounds.json"
FORMATS = ("ogg", "mp3")


def read(path):
    with open(path, "rb") as fh:
        return fh.read()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def format_of(entry):
    """The pack a file's entry goes in: an encoded clip's format, None for a master, a text or a file of its own."""
    ext = entry["path"].rsplit(".", 1)[-1].lower()
    return ext if ext in FORMATS and "master" in entry else None


class Folder:
    """The files of a pack's folder, each as its bytes, whether it is a file there or a clip in a pack."""

    def __init__(self, folder, manifest):
        self.folder = folder
        self.entries = {f["path"]: f for f in manifest.get("files", [])}
        self.packs = manifest.get("packs", {})
        self.whole = {}

    def read(self, name):
        """The file's bytes, or None where there is none."""
        e = self.entries.get(name, {})
        if "at" in e:
            pack = self.packs.get(format_of(e), {}).get("path")
            if pack not in self.whole:
                path = os.path.join(self.folder, pack or "")
                self.whole[pack] = read(path) if pack and os.path.isfile(path) else b""
            data = self.whole[pack][e["at"]:e["at"] + e["bytes"]]
            return data if len(data) == e["bytes"] else None
        path = os.path.join(self.folder, name)
        return read(path) if os.path.isfile(path) else None


def joined(manifest, clips):
    """(the manifest with its packs, {a pack's file name: its bytes}); clips: {path: bytes} of every encoded clip."""
    files, parts, size = [], {f: [] for f in FORMATS}, dict.fromkeys(FORMATS, 0)
    for e in manifest["files"]:
        kind = format_of(e)
        if kind:
            data = clips[e["path"]]
            e = {**e, "bytes": len(data), "sha256": sha(data), "at": size[kind]}
            parts[kind].append(data)
            size[kind] += len(data)
        files.append(e)
    out = {f"sounds.{f}.pack": b"".join(p) for f, p in parts.items() if p}
    packs = {name.split(".")[1]: {"path": name, "bytes": len(data), "sha256": sha(data)} for name, data in out.items()}
    return {**{k: v for k, v in manifest.items() if k not in ("files", "packs")}, "packs": packs, "files": files}, out


def write(folder, manifest, clips):
    """The packs and the manifest into the folder; the clips' own files there are deleted once the packs hold them."""
    manifest, packs = joined(manifest, clips)
    for name, data in packs.items():
        with replacing(os.path.join(folder, name), "wb") as fh:
            fh.write(data)
    with replacing(os.path.join(folder, MANIFEST), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    for path in clips:
        if os.path.isfile(os.path.join(folder, path)):
            os.remove(os.path.join(folder, path))
    return manifest


def problems(manifest, folder):
    """What is wrong with the manifest's packs and the clips in them, as sentences; [] for a folder without packs too."""
    out, packs = [], manifest.get("packs", {})
    clips = {k: [e for e in manifest.get("files", []) if format_of(e) == k] for k in FORMATS}
    if not packs:
        return [f"{e['path']}: a place in a pack, and the manifest has none" for es in clips.values() for e in es if "at" in e]
    for kind in FORMATS:
        pack = packs.get(kind)
        if not clips[kind] and not pack:
            continue
        if not pack:
            out.append(f"packs: none of the {len(clips[kind])} .{kind} clips")
            continue
        path = os.path.join(folder, str(pack.get("path")))
        data = read(path) if os.path.isfile(path) else None
        if data is None or len(data) != pack.get("bytes") or sha(data) != pack.get("sha256"):
            out.append(f"pack {pack.get('path')}: missing, or its size or hash is not the manifest's")
            continue
        end = 0
        for e in clips[kind]:
            if e.get("at") != end or sha(data[end:end + e["bytes"]]) != e.get("sha256"):
                out.append(f"{e['path']}: not at byte {e.get('at')} of {pack['path']} as the manifest says")
            end = (e["at"] if isinstance(e.get("at"), int) else end) + e["bytes"]
        if end != len(data):
            out.append(f"pack {pack['path']}: {len(data)} bytes, its clips end at {end}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--split", metavar="DIR")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    path = os.path.join(a.folder, MANIFEST)
    if not os.path.isfile(path):
        raise SystemExit(f"{a.folder}: no {MANIFEST} (a package is packed by tools/pack_package.py)")
    manifest = json.loads(read(path))
    files = Folder(a.folder, manifest)
    if a.check:
        bad = problems(manifest, a.folder) or ([] if manifest.get("packs") else ["no packs"])
        print("\n".join(bad) or ", ".join(f"{p['path']} {p['bytes']:,} bytes" for p in manifest["packs"].values()) + ": as the manifest says")
        return 1 if bad else 0
    clips = {e["path"]: files.read(e["path"]) for e in manifest["files"] if format_of(e)}
    lost = [p for p, d in clips.items() if d is None or sha(d) != files.entries[p]["sha256"]]
    if lost:
        raise SystemExit(f"missing, or not the manifest's: {', '.join(lost)}")
    if a.split:
        os.makedirs(a.split, exist_ok=True)
        for p, d in clips.items():
            with open(os.path.join(a.split, p), "wb") as fh:
                fh.write(d)
        print(f"{a.split}: {len(clips)} clips")
        return 0
    got = write(a.folder, manifest, clips)
    print(f"{a.folder}: {len(clips)} clips in " + ", ".join(f"{p['path']} ({p['bytes']:,} bytes)" for p in got["packs"].values()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
