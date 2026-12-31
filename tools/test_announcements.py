# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check announcement wording, route coverage and the shared recordings."""
import json
from pathlib import Path
import re
import sys
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from game_lines import LINES, RETIRED  # noqa: E402
from announcements import (CODECS, ICONS, OUTPUT, PHRASES, ROOT, VOICES, gtfs_rows, line_calls, pinned_gtfs, platform_clips,  # noqa: E402
                           platform_notices, roadway, seconds, service_second, stop_key)


class AnnouncementPack(unittest.TestCase):
    def test_phrases(self):
        self.assertEqual(PHRASES["road"], "Výstup do vozovky.")
        self.assertEqual(PHRASES["next"], "Příští zastávka...")
        self.assertEqual(PHRASES["terminus"], "Konečná zastávka, prosíme, vystupte.")
        self.assertEqual(PHRASES["next-request"], "Příští zastávka je na znamení.")
        self.assertEqual(PHRASES["request"], "Zastávka na znamení.")

    def test_roadway_follows_the_facts_over_the_survey(self):
        placement = {"stops": [{"id": "road", "vienna": 4.2}, {"id": "island", "vienna": 6.0},
                               {"id": "rebuilt", "vienna": None}, {"id": "kerb", "vienna": None}]}
        facts = [{"id": "island", "kind": "platform"}, {"id": "rebuilt", "kind": "street"}, {"id": "kerb", "kind": "ground"}]
        self.assertEqual(roadway(placement, facts), {"road", "rebuilt"})

    def test_platform_notices(self):
        self.assertEqual(platform_notices({"a": {"train": [1, 2], "metro": [3, 4]}}, {"a", "b"}),
                         {"a": {"metro": [3, 4], "train": [1, 2], "road": True}, "b": {"road": True}})
        self.assertEqual(service_second(24 * 3600 + 600), 24 * 3600 + 600)
        self.assertEqual(service_second(600), 24 * 3600 + 600)
        self.assertEqual(service_second(5 * 3600), 5 * 3600)

    def test_platform_variant_keeps_the_default(self):
        base, names = stop_key("Stop"), {"Stop": stop_key("Stop")}
        facts = {"Stop": [{"ids": ["b", "d"], "spoken": "Stop on Main Street"}]}
        calls = line_calls(["Stop"] * 3, [("a", False), ("b", True), ("c", False)])
        self.assertEqual(calls[1], {"id": "b", "name": "Stop", "request": True})
        clips = {base: {"text": "Stop."}}
        overrides = platform_clips({"test": calls}, clips, names, facts)
        self.assertEqual(overrides, {"b": stop_key("Stop on Main Street"), "d": stop_key("Stop on Main Street")})
        self.assertEqual(clips[base], {"text": "Stop."})
        with self.assertRaises(ValueError):
            platform_clips({"test": [{"id": "b", "name": "Other"}]}, {base: {"text": "Stop."}}, names, facts)

    def test_compiled_assets(self):
        pack = json.loads((OUTPUT / "manifest.json").read_text(encoding="utf-8"))
        lines = pack["lines"]
        # (the lines built when the pack was last written; a retired line, tools/game_lines.py, goes with its next writing)
        self.assertTrue(set(LINES) <= set(lines) <= set(LINES) | set(RETIRED), set(lines))
        self.assertEqual(tuple(pack["voices"]), VOICES)
        self.assertEqual(pack["speakingRate"], 0.85)
        next_cue = pack["segments"]["next"]
        self.assertEqual(next_cue["text"], "Příští zastávka...")
        self.assertEqual(next_cue["androidSpoken"], "Příští zastávka:")
        terminus = pack["segments"]["terminus"]
        self.assertEqual(terminus["text"], "Konečná zastávka, prosíme, vystupte.")
        by_name = {s["name"]: s for s in lines["17"]}
        self.assertEqual(list(pack["notices"][by_name["Nádraží Holešovice"]["id"]]), ["metro", "train"])
        self.assertNotIn(by_name["Březiněveská"]["id"], pack["notices"])   # (away from the centre: a platform)
        key = pack["names"]["Strossmayerovo náměstí"]
        self.assertEqual(pack["segments"][key]["text"], "Strossmayerovo náměstí.")
        self.assertEqual(pack["segments"][key]["spoken"], "Štrosmajerovo náměstí.")
        self.assertTrue(by_name["U Libušského potoka"]["request"])
        variant = pack["platformClips"]["U469Z4P"]
        for stop in [s for calls in lines.values() for s in calls if s["id"] in pack["platformClips"]]:
            self.assertEqual(stop["name"], "Nákladové nádraží Žižkov")
        self.assertEqual(pack["platformClips"], {"U469Z3P": variant, "U469Z4P": variant})
        self.assertEqual(pack["segments"][variant]["spoken"], "Nákladové nádraží Žižkov v Olšanské ulici.")
        truth = json.loads((ROOT / "data/truth.json").read_text(encoding="utf-8"))
        for name, fact in truth["announcementPronunciations"].items():
            self.assertEqual(pack["segments"][pack["names"][name]]["spoken"], fact["spoken"] + ".")
        names = set()
        for number, stops in lines.items():
            path = ROOT / f"data/line{number}.json"
            if path.exists():
                line = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual([(s["name"], s["request"]) for s in stops],
                                 [(s["name"], s["request"]) for s in line["stops"]])
            names.update(stop["name"] for stop in stops)
        inventory = pack["source"]["inventory"]
        self.assertTrue(set(inventory["names"]) <= pack["names"].keys())
        self.assertTrue(names <= pack["names"].keys())
        self.assertEqual(pack["names"], {name: stop_key(name) for name in pack["names"]})
        self.assertEqual(set(pack["segments"]), set(pack["names"].values()) | PHRASES.keys() | {variant})
        platforms = dict(pack["platformNames"])
        for kind in ("stops", "placement"):
            path = ROOT / f"data/city.{kind}.json"
            if path.exists():
                city = json.loads(path.read_text(encoding="utf-8"))
                self.assertTrue({stop["name"] for stop in city["stops"] if kind == "stops" or stop.get("point")}
                                <= pack["names"].keys())
                platforms.update((stop["id"], stop["name"]) for stop in city["stops"]
                                 if kind == "stops" or stop.get("point"))
        path = ROOT / "data/city.routes.json"
        if path.exists():
            routes = json.loads(path.read_text(encoding="utf-8"))["routes"]
            for route in routes:
                self.assertTrue({platforms[stop[0]] for stop in route["stops"]} <= pack["names"].keys())
        path = ROOT / "data/city.placement.json"
        if path.exists():
            road = roadway(json.loads(path.read_text(encoding="utf-8")), truth["stopPlatforms"]["stops"])
            self.assertEqual({i for i, n in pack["notices"].items() if n.get("road")}, road,
                             "the roadway stops moved: tools/announcements.py --notices-only")
        paths = set()
        for voice in VOICES:
            for codec in CODECS:
                file = pack["packs"][voice][codec]
                self.assertNotIn(file["path"], paths)
                paths.add(file["path"])
                audio = (OUTPUT / file["path"]).read_bytes()
                self.assertEqual(len(audio), file["size"])
                end = 0
                for key in pack["segments"]:
                    offset, length = pack["segments"][key]["clips"][voice][codec]
                    self.assertEqual(offset, end, (voice, codec, key))
                    self.assertGreater(length, 500, (voice, codec, key))
                    if codec == "opus":
                        self.assertEqual(audio[offset:offset + 4], b"OggS")
                        self.assertIn(b"OpusHead", audio[offset:offset + 128])
                    else:
                        self.assertEqual(audio[offset:offset + 3], b"ID3")
                    end = offset + length
                self.assertEqual(end, len(audio))
        self.assertEqual(paths, {p.name for p in OUTPUT.glob("*.pack")})

    def test_notices_say_what_the_timetable_marks(self):
        """The platform's transfers within their span of the day against every tram call's own marks in the pinned feed."""
        pack = json.loads((OUTPUT / "manifest.json").read_text(encoding="utf-8"))
        try:
            archive, _ = pinned_gtfs(pack["source"]["snapshot"])
        except FileNotFoundError:
            self.skipTest("needs the pinned timetable (session.py start --fetch-raw)")
        calls, wrong = dict.fromkeys(("metro", "train"), 0), dict.fromkeys(("metro", "train"), 0)
        with zipfile.ZipFile(archive) as z:
            trams = {r["route_id"] for r in gtfs_rows(z, "routes") if r["route_type"] == "0"}
            trips = {r["trip_id"] for r in gtfs_rows(z, "trips") if r["route_id"] in trams}
            for row in gtfs_rows(z, "stop_times"):
                if row["trip_id"] not in trips:
                    continue
                marks = {ICONS[i] for i in re.findall(r"[A-Z][a-z]", row["stop_icons"]) if i in ICONS}
                spans, t = pack["notices"].get(row["stop_id"], {}), service_second(seconds(row["departure_time"]))
                for mode in calls:
                    said = mode in spans and spans[mode][0] <= t <= spans[mode][1]
                    if mode in spans or mode in marks:
                        calls[mode] += 1
                        wrong[mode] += said != (mode in marks)
        for mode, n in calls.items():   # (measured 0.27 % and 0.20 %: weekend night trams about 5:00)
            self.assertGreater(n, 30000)
            self.assertLess(wrong[mode] / n, 0.005, f"{mode}: {wrong[mode]} of {n} calls")


if __name__ == "__main__":
    unittest.main(verbosity=2)
