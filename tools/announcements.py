# SPDX-License-Identifier: AGPL-3.0-or-later
"""Build citywide announcement packs from PCM masters and the pinned PID and game stop catalogues."""
import argparse
import base64
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import wave
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from atomic import replacing  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "assets/announcements"
VOICES = ("Aoede", "Algieba", "Sulafat")
RATE = 0.85
MASTER_ENCODING = "LINEAR16"
PID_URL = "https://data.pid.cz/PID_GTFS.zip"
CODECS = {
    "opus": ("-c:a", "libopus", "-b:a", "32k", "-vbr", "on", "-f", "ogg"),
    "mp3": ("-c:a", "libmp3lame", "-b:a", "64k", "-ar", "24000", "-write_xing", "0", "-f", "mp3"),
}
PILOT = ("next", "terminus", "Nákladové nádraží Žižkov", "Strossmayerovo náměstí")
ICONS = {"Ma": "metro", "Mb": "metro", "Mc": "metro", "Md": "metro", "Ra": "train", "Sb": "train"}
CLAUSES = {"metro": "Přestup na metro.", "train": "Přestup na vlak.", "road": "Výstup do vozovky."}
PHRASES = {**CLAUSES, "request": "Zastávka na znamení.", "next": "Příští zastávka...",
           "next-request": "Příští zastávka je na znamení.",
           "terminus": "Konečná zastávka, prosíme, vystupte."}


def pinned_gtfs(snapshot):
    snapshots = ROOT / "snapshots"
    manifest = json.loads((snapshots / f"{snapshot}.json").read_text(encoding="utf-8"))
    entry = next(f for g in manifest["groups"] if g["name"] == "gtfs" for f in g["files"])
    local = ROOT / entry["path"]
    if not local.is_file() and (cache := os.environ.get("TRAMDATA_CACHE")):
        local = Path(cache) / "sources" / entry["sha256"]
    with local.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != entry["sha256"]:
            raise ValueError(f"PID GTFS does not match snapshot {snapshot}")
    return local, entry["sha256"]


def seconds(timestamp):
    h, m, s = map(int, timestamp.split(":"))
    return (h * 60 + m) * 60 + s


def gtfs_rows(archive, filename):
    with io.TextIOWrapper(archive.open(filename + ".txt"), encoding="utf-8-sig", newline="") as source:
        yield from csv.DictReader(source)


def read_timetable(archive, lines):
    """Read the pinned stop occurrences once, including both halves of a through run."""
    with zipfile.ZipFile(archive) as z:
        stop_names = {r["stop_id"]: r["stop_name"] for r in gtfs_rows(z, "stops")}
        gtfs_routes = {f"L{line}" for line in lines}
        trip_ids = {r["trip_id"]: r for r in gtfs_rows(z, "trips") if r["route_id"] in gtfs_routes}
        trips = defaultdict(list)
        for row in gtfs_rows(z, "stop_times"):
            if row["trip_id"] in trip_ids:
                trips[row["trip_id"]].append(row)
    by_line = defaultdict(list)
    for tid, trip in trips.items():
        trip.sort(key=lambda row: int(row["stop_sequence"]))
        by_line[trip_ids[tid]["route_id"][1:]].append((trip_ids[tid], trip))
    return stop_names, by_line


def timetable_pattern(data, stop_names, by_line):
    """Use the common platform transfers across the exact matching timetable trips."""
    line = data["line"]
    names = [s["name"] for s in data["stops"]]
    expected_times = {tuple(trip) for trip in data["timetable"]}
    matched, patterns = set(), set()

    def matching_trips(number, sequence):
        return [(meta, trip) for meta, trip in by_line[number]
                if [stop_names[row["stop_id"]] for row in trip] == sequence]

    def consider(trip):
        times = tuple(seconds(row["departure_time"]) for row in trip)
        if times in expected_times:
            matched.add(times)
            patterns.add(tuple((row["stop_id"], frozenset(ICONS[icon] for icon in
                                re.findall(r"[A-Z][a-z]", row["stop_icons"]) if icon in ICONS),
                                "3" in (row["pickup_type"], row["drop_off_type"])) for row in trip))

    if data.get("segments"):
        first, onward = data["segments"]
        change = onward["from"]
        continuations = defaultdict(list)
        for meta, trip in matching_trips(onward["line"], names[change:]):
            if meta.get("block_id"):
                continuations[(meta["block_id"], trip[0]["stop_id"])].append(trip)
        for meta, trip in matching_trips(first["line"], names[:change + 1]):
            for after in continuations[(meta.get("block_id"), trip[-1]["stop_id"])]:
                consider(trip[:-1] + after)
    else:
        for meta, trip in matching_trips(line, names):
            if meta["direction_id"] == "0":
                consider(trip)
    if matched != expected_times or not patterns:
        raise ValueError(f"Line {line}: {len(matched)}/{len(expected_times)} trips match, {len(patterns)} announcement patterns")
    pattern = []
    varied = 0
    for stop, rows in zip(data["stops"], zip(*patterns, strict=True), strict=True):
        ids, modes, flags = zip(*rows, strict=True)
        request = bool(stop.get("request"))
        if len(set(ids)) != 1 or request not in flags:
            raise ValueError(f"Line {line}, {stop['name']}: PID platforms or request flags differ from the built run")
        common = frozenset.intersection(*modes)
        varied += len(set(modes)) > 1
        pattern.append((ids[0], common, request))
    if varied:
        print(f"Line {line}: {varied} calls have trip-specific transfer icons, kept only shared modes", flush=True)
    return pattern


def stop_key(name):
    return "stop-" + hashlib.sha256(name.encode()).hexdigest()[:16]


def stop_text(name, pronunciations):
    segment = {"text": name + "."}
    if name in pronunciations:
        segment["spoken"] = pronunciations[name]["spoken"] + "."
    return segment


def announcement_plan(names, pattern, stop_facts, pronunciations):
    clips = dict(PHRASES)
    spoken = {}
    name_ids = {}
    for name in names:
        key = name_ids.setdefault(name, stop_key(name))
        clips[key] = name + "."
        if name in pronunciations:
            spoken[key] = pronunciations[name]["spoken"] + "."

    entries = []
    for index, (name, (stop_id, modes, request)) in enumerate(zip(names, pattern, strict=True)):
        next_name = names[index + 1] if index + 1 < len(names) else None
        kinds = set(modes)
        # Use the same directional stop facts as tools/lint.js stopFacts.
        if any(fact["name"] == name and fact["type"] == "street" and
               (fact.get("towards") == "*" or fact.get("from") in names[:index] or
                fact.get("towards") in names[index + 1:])
               for fact in stop_facts):
            kinds.add("road")
        segments = [name_ids[name]]
        if request:
            segments.append("request")
        segments.extend(kind for kind in CLAUSES if kind in kinds)
        if next_name:
            segments.extend(("next", name_ids[next_name]))
            if pattern[index + 1][2]:
                segments.append("next-request")
        else:
            segments.append("terminus")
        entries.append({"id": stop_id, "name": name, "request": request, "segments": segments})
    used = {key for stop in entries for key in stop["segments"]}
    segments = {key: {"text": text} for key, text in clips.items() if key in used}
    if "next" in segments:
        segments["next"]["androidSpoken"] = "Příští zastávka:"
    for key, text in spoken.items():
        segments[key]["spoken"] = text
    return entries, segments


def assemble(archive, routes, truth):
    numbers = {part["line"] for data in routes for part in data.get("segments", [data])}
    stop_names, timetable = read_timetable(archive, numbers)
    lines, segments = {}, {}
    for data in routes:
        names = [s["name"] for s in data["stops"]]
        pattern = timetable_pattern(data, stop_names, timetable)
        entries, clips = announcement_plan(names, pattern, truth["stops"], truth["announcementPronunciations"])
        lines[data["line"]] = entries
        segments.update(clips)
        print(f"Line {data['line']}: {len(entries)} calls, {len(data['timetable'])} matched trips", flush=True)
    return lines, dict(sorted(segments.items()))


def synthesize(project, token, voice, text):
    body = {
        "input": {"text": text},
        "voice": {"name": f"cs-CZ-Chirp3-HD-{voice}", "languageCode": "cs-CZ"},
        "audioConfig": {"audioEncoding": MASTER_ENCODING, "speakingRate": RATE},
    }
    request = urllib.request.Request("https://texttospeech.googleapis.com/v1/text:synthesize",
                                     data=json.dumps(body).encode("utf-8"), headers={
                                         "Authorization": "Bearer " + token, "x-goog-user-project": project,
                                         "Content-Type": "application/json",
                                     })
    for attempt, delay in enumerate((5, 10, 20, 40, 0)):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                return base64.b64decode(json.load(response)["audioContent"], validate=True)
        except urllib.error.HTTPError as error:
            if not delay or error.code not in {429, 500, 502, 503, 504}:
                raise
            if attempt == 0:
                print(f"Chirp returned HTTP {error.code}; retrying after a pause", flush=True)
            time.sleep(delay)


def inventory(archive):
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    with zipfile.ZipFile(archive) as feed:
        info = next(gtfs_rows(feed, "feed_info"))
        trams = {r["route_id"] for r in gtfs_rows(feed, "routes") if r["route_type"] == "0"}
        trips = {r["trip_id"] for r in gtfs_rows(feed, "trips") if r["route_id"] in trams}
        ids = {s["stop_id"] for s in gtfs_rows(feed, "stop_times") if s["trip_id"] in trips
               and (s["pickup_type"], s["drop_off_type"]) != ("1", "1")}
        names = {s["stop_name"] for s in gtfs_rows(feed, "stops") if s["stop_id"] in ids}
    if not names:
        raise ValueError(f"No tram passenger calls in {archive.name}")
    return {"url": PID_URL, "sha256": digest, "licence": "CC BY 4.0, ROPID",
            "from": info["feed_start_date"], "through": info["feed_end_date"],
            "names": sorted(names)}


def extend_catalogue(lines, segments, city, placement, routes, timetable, source, pronunciations):
    platforms = {s["id"]: s["name"] for s in city["stops"]}
    platforms.update((s["id"], s["name"]) for s in placement["stops"] if s.get("point"))
    missing = {stop[0] for route in routes["routes"] for stop in route["stops"]} - platforms.keys()
    with zipfile.ZipFile(timetable) as feed:
        aliases = {s["stop_id"]: s["stop_name"] for s in gtfs_rows(feed, "stops") if s["stop_id"] in missing}
    if aliases.keys() != missing:
        raise ValueError(f"No stop names for the city's route platforms {sorted(missing - aliases.keys())}")
    platforms.update(aliases)
    names = {stop["name"] for run in lines.values() for stop in run} | set(platforms.values()) | set(source["names"])
    # Keep neighbouring clips together on the most frequently used patterns.
    ordered = {}
    for route in sorted(routes["routes"], key=lambda r: -r.get("trips", 0)):
        for stop in route["stops"]:
            if stop[0] in platforms:
                ordered[platforms[stop[0]]] = None
    ordered.update(dict.fromkeys(sorted(names - ordered.keys())))
    stops = {name: stop_key(name) for name in ordered}
    for name, key in stops.items():
        segments.setdefault(key, stop_text(name, pronunciations))
    for key, text in PHRASES.items():
        segments.setdefault(key, {"text": text})
    segments["next"]["androidSpoken"] = "Příští zastávka:"
    return stops, aliases


def pcm_master(cache, voice, text):
    request = json.dumps([voice, RATE, MASTER_ENCODING, text], ensure_ascii=False).encode()
    return cache / voice.lower() / (hashlib.sha256(request).hexdigest() + ".wav")


def render_masters(jobs, project, gcloud, pool):
    missing = {path: (path, voice, text) for path, voice, text in jobs if not path.is_file()}.values()
    if not missing:
        return
    if not project:
        raise ValueError("--project is required for missing WAV masters")
    token = subprocess.run([gcloud, "auth", "application-default", "print-access-token"],
                           check=True, capture_output=True, text=True).stdout.strip()
    lock = threading.Lock()
    last_request = 0.0

    def render(job):
        nonlocal last_request
        path, voice, text = job
        with lock:
            time.sleep(max(0, last_request + 0.36 - time.monotonic()))
            last_request = time.monotonic()
        wav = synthesize(project, token, voice, text)
        with wave.open(io.BytesIO(wav), "rb") as source:
            if source.getsampwidth() != 2 or source.getnchannels() != 1 or source.getnframes() < 1000:
                raise ValueError(f"Invalid PCM for {voice}, {text}")
        path.parent.mkdir(parents=True, exist_ok=True)
        with replacing(path, "wb") as stream:
            stream.write(wav)

    print(f"Requesting {len(missing)} LINEAR16 masters", flush=True)
    for i, _ in enumerate(pool.map(render, missing), 1):
        if i % 50 == 0 or i == len(missing):
            print(f"WAV masters saved: {i}/{len(missing)}", flush=True)


def encode(ffmpeg, master, codec):
    command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(master),
               "-map_metadata", "-1", "-ac", "1", "-fflags", "+bitexact", *CODECS[codec], "pipe:1"]
    return subprocess.run(command, capture_output=True, check=True).stdout


def write_packs(manifest, cache, ffmpeg, pool):
    segments = manifest["segments"]
    for segment in segments.values():
        segment["clips"] = {}
    pack_index = manifest["packs"] = {}
    files = {}
    for voice in VOICES:
        pack_index[voice] = {}
        for group, keys in (("common", tuple(PHRASES)), ("stops", tuple(manifest["names"].values()))):
            masters = [pcm_master(cache, voice, segments[k].get("spoken", segments[k]["text"])) for k in keys]
            for codec in CODECS:
                name = f"{voice.lower()}.{group}.{codec}.pack"
                stream = io.BytesIO()
                encoded = pool.map(lambda m, c=codec: encode(ffmpeg, m, c), masters)
                for key, audio in zip(keys, encoded, strict=True):
                    if not audio:
                        raise ValueError(f"Empty {codec} clip for {voice}, {key}")
                    clips = segments[key]["clips"].setdefault(voice, {})
                    clips[codec] = [stream.tell(), len(audio)]
                    stream.write(audio)
                files[name] = stream.getvalue()
                length = stream.tell()
                pack_index[voice].setdefault(group, {})[codec] = {"path": name, "size": length}
                print(f"{name}: {length} bytes", flush=True)
    digest = hashlib.sha256(json.dumps(manifest, ensure_ascii=False).encode())
    for path, content in sorted(files.items()):
        digest.update(content)
        with replacing(OUTPUT / path, "wb") as stream:
            stream.write(content)
    manifest["audioVersion"] = digest.hexdigest()[:16]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", help="Google Cloud quota project with Text-to-Speech enabled")
    parser.add_argument("--gcloud", default="gcloud", help="path to the authenticated Google Cloud CLI")
    parser.add_argument("--ffmpeg", default="ffmpeg", help="path to FFmpeg with libopus and libmp3lame")
    parser.add_argument("--cache", type=Path, default=ROOT / "reports/announcement-wav")
    parser.add_argument("--inventory-gtfs", type=Path, help="official PID archive to pin for the stop-name inventory")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--inventory-only", action="store_true", help="print coverage and new names without synthesis")
    mode.add_argument("--masters-only", action="store_true", help="cache WAV masters without encoding packs")
    mode.add_argument("--pilot", action="store_true", help="save a small set of WAV masters and audition files")
    args = parser.parse_args()
    data_dir = ROOT / "data"
    snapshot = json.loads((data_dir / "MANIFEST.json").read_text(encoding="utf-8"))["snapshot"]
    archive, source_hash = pinned_gtfs(snapshot)
    index = json.loads((data_dir / "lines.json").read_text(encoding="utf-8"))
    routes = [json.loads((data_dir / f"line{item['line']}.json").read_text(encoding="utf-8")) for item in index]
    truth = json.loads((ROOT / "data/truth.json").read_text(encoding="utf-8"))
    lines, segments = assemble(archive, routes, truth)
    target = OUTPUT / "manifest.json"
    previous = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {}
    source = inventory(args.inventory_gtfs) if args.inventory_gtfs else previous.get("source", {}).get("inventory")
    if source is None:
        parser.error("--inventory-gtfs is required to pin the first stop-name inventory")
    city_data = [json.loads((data_dir / f"city.{kind}.json").read_text(encoding="utf-8"))
                 for kind in ("stops", "placement", "routes")]
    names, aliases = extend_catalogue(lines, segments, *city_data, data_dir / "tram.gtfs.zip",
                                     source, truth["announcementPronunciations"])
    manifest = {
        "voices": list(VOICES), "speakingRate": RATE, "masterEncoding": MASTER_ENCODING,
        "source": {"snapshot": snapshot, "gtfsSha256": source_hash, "inventory": source,
                   "timetable": "https://pid.cz/en/opendata/",
                   "roadway": "data/truth.json stops (maintainer, 2026-10-23 and 2026-11-28)",
                   "pronunciations": "data/truth.json announcementPronunciations (maintainer, 2026-11-28)"},
        "synthesis": "Google Cloud Czech Chirp 3 HD",
        "outputTerms": "https://cloud.google.com/text-to-speech/docs/basics",
        "lines": lines,
        "names": names,
        "platformNames": aliases,
        "segments": segments,
    }
    chars = sum(len(segment.get("spoken", segment["text"])) for segment in segments.values())
    print(f"{len(names)} stop names, {len(segments)} segments, {chars} characters per voice", flush=True)
    if args.inventory_only:
        print(json.dumps({"feed": source, "cityOnly": sorted(names.keys() - set(source["names"])),
                          "newNames": sorted(name for name, key in names.items()
                                             if key not in previous.get("segments", {}))}, ensure_ascii=False))
        return
    keys = [names.get(text, text) for text in PILOT] if args.pilot else list(segments)
    jobs = {}
    for voice in VOICES:
        for key in keys:
            text = segments[key].get("spoken", segments[key]["text"])
            jobs[voice, key] = (pcm_master(args.cache, voice, text), voice, text)
    with ThreadPoolExecutor(max_workers=4) as pool:
        render_masters(jobs.values(), args.project, args.gcloud, pool)
        if args.masters_only:
            return
        if args.pilot:
            directory = args.cache / "pilot"
            directory.mkdir(parents=True, exist_ok=True)
            for (voice, key), (master, _, _) in jobs.items():
                for codec in CODECS:
                    suffix = "ogg" if codec == "opus" else "mp3"
                    (directory / f"{voice.lower()}-{key}.{suffix}").write_bytes(encode(args.ffmpeg, master, codec))
            print(f"Pilot clips: {directory}", flush=True)
            return
        write_packs(manifest, args.cache, args.ffmpeg, pool)
    with replacing(target, encoding="utf-8") as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(f"{len(lines)} verified running schedules, {len(segments)} segments × {len(VOICES)} voices")


if __name__ == "__main__":
    main()
