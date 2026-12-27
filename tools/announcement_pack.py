# SPDX-License-Identifier: AGPL-3.0-or-later
"""Make an authoring template, check recordings, or build a local stop announcement pack."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parent))
from atomic import replacing  # noqa: E402

CATALOGUE = Path(__file__).resolve().parents[1] / "assets/announcements/manifest.json"
CODECS = {
    "opus": ("-c:a", "libopus", "-b:a", "32k", "-vbr", "on", "-f", "ogg"),
    "mp3": ("-c:a", "libmp3lame", "-b:a", "64k", "-ar", "24000", "-write_xing", "0", "-f", "mp3"),
}
FIELDS = ("key", "text", "spoken", "file")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path, value):
    with replacing(path, encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def encode(ffmpeg, recording, codec):
    command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(recording), "-map", "0:a:0",
               "-map_metadata", "-1", "-ac", "1", "-fflags", "+bitexact", *CODECS[codec], "pipe:1"]
    result = subprocess.run(command, capture_output=True, timeout=60)
    if result.returncode or not result.stdout:
        raise ValueError(f"{recording}: {result.stderr.decode(errors='replace').strip() or 'empty audio'}")
    return result.stdout


def write_packs(manifest, directory, jobs, pool):
    """Build all payloads before writing, with offsets measured from the exact published bytes."""
    manifest["packs"] = {}
    manifest.pop("audioVersion", None)
    for segment in manifest["segments"].values():
        segment["clips"] = {}
    files = {}
    for voice, stem, clip in jobs:
        manifest["packs"][voice] = {}
        for codec in CODECS:
            path = f"{stem}.{codec}.pack"
            stream = io.BytesIO()
            keys = tuple(manifest["segments"])
            encoded = pool.map(clip, keys, (codec,) * len(keys))
            for key, audio in zip(keys, encoded, strict=True):
                if not audio:
                    raise ValueError(f"Empty {codec} clip for {voice}, {key}")
                refs = manifest["segments"][key]["clips"].setdefault(voice, {})
                refs[codec] = [stream.tell(), len(audio)]
                stream.write(audio)
            files[path] = stream.getvalue()
            manifest["packs"][voice][codec] = {"path": path, "size": stream.tell()}
    digest = hashlib.sha256(json.dumps(manifest, ensure_ascii=False).encode())
    directory.mkdir(parents=True, exist_ok=True)
    for path, content in sorted(files.items()):
        digest.update(content)
        with replacing(directory / path, "wb") as stream:
            stream.write(content)
        print(f"{path}: {len(content):,} bytes")
    manifest["audioVersion"] = digest.hexdigest()[:16]
    write_json(directory / "manifest.json", manifest)


def new_template(directory, catalogue):
    if directory.exists() and any(directory.iterdir()):
        raise ValueError(f"{directory} already contains files. Choose a new or empty directory.")
    manifest = load_json(catalogue)
    template = {key: manifest[key] for key in ("source", "lines", "names", "platformNames", "segments")}
    for key in ("platformClips", "notices"):
        template[key] = manifest.get(key, {})
    for segment in template["segments"].values():
        segment.pop("clips", None)
    (directory / "recordings").mkdir(parents=True, exist_ok=True)
    write_json(directory / "catalogue.json", template)
    with (directory / "recordings.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, FIELDS)
        writer.writeheader()
        for i, (key, segment) in enumerate(template["segments"].items(), 1):
            text = segment["text"]
            plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
            slug = re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")[:55] or key
            writer.writerow(dict(key=key, text=text, spoken=segment.get("spoken", text),
                                 file=f"recordings/{i:03d}-{slug}.wav"))
    print(f"{len(template['segments'])} recording slots in {directory / 'recordings.csv'}")


def read_recordings(directory, segments):
    directory = directory.resolve()
    files = {}
    with (directory / "recordings.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            key = row.get("key")
            if key not in segments or key in files:
                raise ValueError(f"Unknown or repeated key in recordings.csv: {key!r}")
            entry = (row.get("file") or "").strip()
            path = (directory / entry).resolve()
            if entry and not path.is_relative_to(directory):
                raise ValueError(f"{key}: recording path must stay inside the project directory")
            files[key] = path if entry and path.is_file() else None
    missing = [key for key in segments if files.get(key) is None]
    return files, missing


def preview_clips(catalogue, voice, keys):
    source = load_json(catalogue)
    if voice not in source["packs"]:
        raise ValueError(f"Unknown preview voice {voice!r}. Available: {', '.join(source['voices'])}")
    for key in keys:
        if key not in source["segments"]:
            raise ValueError(f"The preview voice has no clip for {key}")
    base = catalogue.parent.resolve()
    payloads = {}
    for codec in CODECS:
        file = source["packs"][voice][codec]
        path = (base / file["path"]).resolve()
        if not path.is_relative_to(base):
            raise ValueError(f"{path}: preview pack must stay beside its catalogue")
        payloads[codec] = path.read_bytes()
        if len(payloads[codec]) != file["size"]:
            raise ValueError(f"{path}: preview pack size does not match the manifest")

    def clip(key, codec):
        offset, length = source["segments"][key]["clips"][voice][codec]
        if offset < 0 or length <= 0 or offset + length > len(payloads[codec]):
            raise ValueError(f"{voice}, {key}: preview clip is outside the {codec} pack")
        return payloads[codec][offset:offset + length]

    return clip


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action, help_text in (("template", "export the recording list"), ("check", "list missing files"),
                              ("build", "write a drop-in announcement catalogue and both codecs")):
        command = commands.add_parser(action, help=help_text)
        command.add_argument("directory", type=Path, help="authoring directory")
        if action != "check":
            command.add_argument("--catalogue", type=Path, default=CATALOGUE,
                                 help="source announcement manifest for the template or preview voice")
        if action == "build":
            command.add_argument("--voice", required=True, help="name displayed in the game's voice menu")
            command.add_argument("--credit", required=True, help="recording or synthesis credit")
            command.add_argument("--license", required=True, help="license identifier or private-use terms")
            command.add_argument("--output", type=Path, help="destination directory (default: DIRECTORY/pack)")
            command.add_argument("--fill-from", help="use a built-in voice for missing files in a labeled preview")
            command.add_argument("--ffmpeg", default="ffmpeg", help="FFmpeg with libopus and libmp3lame")
    args = parser.parse_args(argv)
    try:
        if args.action == "template":
            new_template(args.directory, args.catalogue)
            return 0
        manifest = load_json(args.directory / "catalogue.json")
        files, missing = read_recordings(args.directory, manifest["segments"])
        print(f"{len(manifest['segments']) - len(missing)}/{len(manifest['segments'])} recordings supplied")
        if args.action == "check" or (missing and not args.fill_from):
            for key in missing:
                print(f"Missing {key}: {manifest['segments'][key]['text']}")
            return 1 if missing else 0
        voice = args.voice.strip()
        if not voice or voice.lower() in {"off", "browser"}:
            raise ValueError("Choose a voice name other than off or browser")
        output = args.output or args.directory / "pack"
        if output.resolve() == args.catalogue.resolve().parent:
            raise ValueError("Build into a separate directory and test it before replacing a site's catalogue")
        placeholder = preview_clips(args.catalogue, args.fill_from, missing) if missing else None
        if placeholder:
            manifest["previewVoice"] = args.fill_from
            voice += " (preview)"
        manifest.update(voices=[voice], speakingRate=0.85, credit=args.credit, license=args.license)

        def clip(key, codec):
            path = files.get(key)
            return encode(args.ffmpeg, path, codec) if path else placeholder(key, codec)

        with ThreadPoolExecutor(max_workers=4) as pool:
            write_packs(manifest, output, [(voice, "voice", clip)], pool)
        print(f"{voice}: ready in {output}")
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
