# SPDX-License-Identifier: AGPL-3.0-or-later
"""Time synchronous Playwright calls in one functional test child (test_all.py --profile-pages, #1441)."""
from collections import Counter
from contextlib import ExitStack
from functools import wraps
import json
from pathlib import Path
import re
import runpy
import sys
import time
from unittest.mock import patch


def measure(cls, method, phase, totals, sites):
    original = getattr(cls, method)

    @wraps(original)
    def timed(*args, **kwargs):
        caller = sys._getframe(1)
        site = f"{Path(caller.f_code.co_filename).name}:{caller.f_lineno} {method}"
        del caller
        # A stepping script can also set up a pilot or read the result. Attribute the
        # whole call to driving, without adding probes inside the simulation loop.
        key = phase
        if phase == "evaluate":
            script = args[1] if len(args) > 1 else kwargs.get("expression")
            if isinstance(script, str) and re.search(r"\.step\s*\(", script):
                key = "drive"
        start = time.monotonic()
        try:
            return original(*args, **kwargs)
        finally:
            elapsed = time.monotonic() - start
            totals[key] += elapsed
            sites[site] += elapsed

    return patch.object(cls, method, timed)


def main():
    from playwright.sync_api import BrowserType, Page

    # Operate only in this test's own process. No change to the browser or the page clock.
    totals, sites = Counter(), Counter()
    with ExitStack() as stack:
        stack.enter_context(measure(BrowserType, "launch", "launch", totals, sites))
        for phase, methods in (("navigation", ("goto", "reload")),
                               ("evaluate", ("evaluate", "evaluate_handle")),
                               ("wait", ("wait_for_function", "wait_for_selector", "wait_for_timeout", "wait_for_load_state"))):
            for method in methods:
                stack.enter_context(measure(Page, method, phase, totals, sites))
        sys.argv.pop(0)
        try:
            runpy.run_path(sys.argv[0], run_name="__main__")
        finally:
            data = {k: round(v, 3) for k, v in totals.items()}
            data["sites"] = {k: round(v, 3) for k, v in sites.most_common(12)}
            print("\nPAGE_PROFILE " + json.dumps(data), flush=True)


if __name__ == "__main__":
    main()
