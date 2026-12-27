# SPDX-License-Identifier: AGPL-3.0-or-later
"""PID six-row departure boards (#1572), worker timetable and tile-owned faces.
python -P -E tools/test_pid_boards.py  (free port, browser, mounted check needs data/)
"""
import faulthandler
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import street_models  # noqa: E402


def main():
    faulthandler.dump_traceback_later(180, exit=True)
    data = street_models.ROOT / "data"
    with sync_playwright() as p, street_models.bench(p, "pid_boards") as call:
        for name in ("layout", "running", "connectors", "fullZip", "mounted"):
            if name == "mounted" and not all((data / f).exists() for f in ("tram.gtfs.zip", "city.stops.json")):
                print("SKIP mounted boards, needs snapshot data")
                continue
            print("ok", call(name), flush=True)


if __name__ == "__main__":
    main()
