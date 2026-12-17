# SPDX-License-Identifier: AGPL-3.0-or-later
"""Check announcement wording, route coverage and the shared recordings."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from announcements import CODECS, OUTPUT, PHRASES, ROOT, VOICES, announcement_plan, platform_clips, stop_key  # noqa: E402


class AnnouncementPack(unittest.TestCase):
    def test_sentence_order_and_terminus(self):
        names = ["First", "Transfer", "Last"]
        facts = [{"name": "Transfer", "type": "street", "from": "First"}]
        pattern = [("s1", set(), False), ("s2", {"metro", "train"}, True), ("s3", set(), False)]
        pronunciations = {"Transfer": {"spoken": "Spoken"}}
        (first, transfer, last), clips = announcement_plan(names, pattern, facts, pronunciations)
        a, b, c = (s["segments"][0] for s in (first, transfer, last))
        self.assertEqual(first["segments"], [a, "next", b, "next-request"])
        self.assertEqual(transfer["segments"], [b, "request", "metro", "train", "road", "next", c])
        self.assertEqual(last["segments"], [c, "terminus"])
        self.assertEqual(clips[b]["text"], "Transfer.")
        self.assertEqual(clips[b]["spoken"], "Spoken.")
        self.assertEqual(clips["next"]["text"], "Příští zastávka...")
        self.assertEqual(clips["next"]["androidSpoken"], "Příští zastávka:")
        self.assertEqual(clips["terminus"]["text"], "Konečná zastávka, prosíme, vystupte.")
        self.assertEqual(clips["next-request"]["text"], "Příští zastávka je na znamení.")
        self.assertEqual(clips["request"]["text"], "Zastávka na znamení.")

    def test_reverse_stop_fact_does_not_apply(self):
        pattern = [("s1", set(), False), ("s2", set(), False), ("s3", set(), False)]
        truth = json.loads((ROOT / "data/truth.json").read_text(encoding="utf-8"))
        names = ["Kobylisy", "Březiněveská", "Líbeznická"]
        entries, clips = announcement_plan(names, pattern, truth["stops"], {})
        self.assertNotIn("road", entries[1]["segments"])
        self.assertNotIn("road", clips)
        entries, clips = announcement_plan(names[::-1], pattern[::-1], truth["stops"], {})
        self.assertIn("road", entries[1]["segments"])
        self.assertEqual(clips["road"]["text"], "Výstup do vozovky.")

    def test_platform_variant_keeps_the_default(self):
        pattern = [("a", set(), False), ("b", set(), True), ("c", set(), False)]
        calls, clips = announcement_plan(["Stop"] * 3, pattern, [], {})
        base = stop_key("Stop")
        facts = {"Stop": [{"ids": ["b", "d"], "spoken": "Stop on Main Street"}]}
        overrides = platform_clips({"test": calls}, clips, {"Stop": base}, facts)
        key = overrides["b"]
        self.assertEqual(overrides["d"], key)
        self.assertEqual(calls[0]["segments"], [base, "next", key, "next-request"])
        self.assertEqual(calls[1]["segments"], [key, "request", "next", base])
        self.assertEqual(calls[2]["segments"], [base, "terminus"])
        self.assertEqual(clips[base], {"text": "Stop."})

    def test_compiled_assets(self):
        pack = json.loads((OUTPUT / "manifest.json").read_text(encoding="utf-8"))
        lines = pack["lines"]
        self.assertEqual(set(lines), {"9", "17", "22", "23", "37"})
        self.assertEqual(tuple(pack["voices"]), VOICES)
        self.assertEqual(pack["speakingRate"], 0.85)
        next_cue = pack["segments"]["next"]
        self.assertEqual(next_cue["text"], "Příští zastávka...")
        self.assertEqual(next_cue["androidSpoken"], "Příští zastávka:")
        terminus = pack["segments"]["terminus"]
        self.assertEqual(terminus["text"], "Konečná zastávka, prosíme, vystupte.")
        by_name = {s["name"]: s for s in lines["17"]}
        self.assertEqual(by_name["Nádraží Holešovice"]["segments"][1:3], ["metro", "train"])
        self.assertNotIn("road", by_name["Březiněveská"]["segments"])
        key = by_name["Strossmayerovo náměstí"]["segments"][0]
        self.assertEqual(pack["segments"][key]["text"], "Strossmayerovo náměstí.")
        self.assertEqual(pack["segments"][key]["spoken"], "Štrosmajerovo náměstí.")
        self.assertEqual(by_name["Modřanská rokle"]["segments"][-1], "next-request")
        self.assertEqual(by_name["U Libušského potoka"]["segments"][1], "request")
        self.assertEqual(lines["9"][29]["name"], "Nákladové nádraží Žižkov")
        self.assertIn("next", lines["9"][29]["segments"])
        variant = pack["platformClips"]["U469Z4P"]
        self.assertEqual(pack["platformClips"], {"U469Z3P": variant, "U469Z4P": variant})
        self.assertEqual(pack["segments"][variant]["spoken"], "Nákladové nádraží Žižkov v Olšanské ulici.")
        self.assertEqual(lines["9"][28]["segments"][-1], variant)
        self.assertEqual(lines["9"][29]["segments"][0], variant)
        truth = json.loads((ROOT / "data/truth.json").read_text(encoding="utf-8"))
        for name, fact in truth["announcementPronunciations"].items():
            self.assertEqual(pack["segments"][pack["names"][name]]["spoken"], fact["spoken"] + ".")
        used, names = set(), set()
        for number, stops in lines.items():
            self.assertEqual(stops[-1]["segments"][-1], "terminus")
            path = ROOT / f"data/line{number}.json"
            if path.exists():
                line = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual([(s["name"], s["request"]) for s in stops],
                                 [(s["name"], s["request"]) for s in line["stops"]])
            for stop in stops:
                key = stop["segments"][0]
                names.add(stop["name"])
                self.assertEqual(pack["platformClips"].get(stop["id"], pack["names"][stop["name"]]), key)
                used.update(stop["segments"])
        inventory = pack["source"]["inventory"]
        self.assertTrue(set(inventory["names"]) <= pack["names"].keys())
        self.assertTrue(names <= pack["names"].keys())
        self.assertEqual(pack["names"], {name: stop_key(name) for name in pack["names"]})
        self.assertTrue(used <= set(pack["segments"]))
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
