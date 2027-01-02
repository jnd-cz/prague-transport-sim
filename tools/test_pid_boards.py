# SPDX-License-Identifier: AGPL-3.0-or-later
"""PID six-row departure boards (#1572), worker timetable and tile-owned faces.
python -P -E tools/test_pid_boards.py  (free port, browser, mounted check needs data/)
"""
import faulthandler
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import street_models  # noqa: E402


def mounted_records(data):
    """Run the actual furniture rule and tile codec in memory (flat ground for the JS comparison)."""
    import city_placement
    import tile_file
    import tile_platforms
    def read(name):
        return json.loads((data / name).read_text(encoding="utf8"))

    sites = tile_platforms.board_sites(read("truth.json"))
    plc = read("city.placement.json")
    stops = {st["id"]: st for st in read("city.stops.json")["stops"]}
    net = city_placement.Net(read("city.graph.json"))
    things, counts = tile_platforms.furniture(plc["stops"], stops, net, lambda e: lambda m: 200, lambda x, y: 200,
                                             500, 0, 0, boards=sites, shelters=plc["shelters"])
    records = []
    for tile in things.values():
        if tile["boards"]:
            blob = tile_platforms.platforms_file("test", plc["graph"], [], (0, 0, 500, 500), tile)
            records.extend(tile_file.unpack(blob)[0]["boards"])
    if counts["signs"] <= len(sites) or sorted(s["id"] for s in records) != sorted(sites):
        raise AssertionError("each confirmed platform exactly once, no other signs")
    return records


def checks(data, call):
    for name in ("layout", "running", "ride", "connectors", "fullZip"):
        print("ok", call(name), flush=True)
    needed = ("tram.gtfs.zip", "city.stops.json", "city.graph.json", "city.placement.json")
    missing = [f for f in needed if not (data / f).exists()]
    if missing:
        print("skip: mounted PID boards need " + ", ".join(missing))
    else:
        print("ok", call("mounted", mounted_records(data)), flush=True)


def main():
    faulthandler.dump_traceback_later(180, exit=True)
    with sync_playwright() as p, street_models.bench(p, "pid_boards") as call:
        checks(street_models.ROOT / "data", call)


if __name__ == "__main__":
    main()
