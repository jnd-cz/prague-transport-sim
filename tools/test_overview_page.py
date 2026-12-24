# SPDX-License-Identifier: AGPL-3.0-or-later
"""The project's overview page (overview.html, src/overview.js, #826) at phone and desktop width:
python -P -E tools/test_overview_page.py [--shots DIR]
A real snapshot (tools/overview.py, without uploading) and the real review sets (tools/review_sets.py, without GitHub,
no answers), served by the test on a free port (nothing written in the checkout): every section in its order, the
review sets counted, no sideways scroll, no page error. Then a made-up snapshot: an old one shows red, and a title
with markup stays text; a made-up running rebuild shows its steps (#1142). --shots saves a full page at each width (the PR's pictures)."""
import copy
import faulthandler
import json
import os
import sys
import threading
import time

from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu  # noqa: E402  (Chromium on the GPU where it has one, #463)
import overview  # noqa: E402
import review_sets  # noqa: E402
import serve  # noqa: E402

EVIL = '<img src=x onerror="window.pwned=1">'


class Quiet(serve.NoCache):
    def log_message(self, *args):
        pass


def route(page, files):
    def handle(r):
        path = r.request.url.split("/", 3)[3].split("?")[0]
        if path in files:
            return r.fulfill(status=200, content_type="application/json", body=json.dumps(files[path]))
        if path.startswith(("review.php", "reports/reviews/")):
            return r.fulfill(status=404, body="")
        return r.continue_()
    page.route("**/*", handle)


def main():
    faulthandler.dump_traceback_later(300, exit=True)  # (page.evaluate has no time limit)
    shots = sys.argv[sys.argv.index("--shots") + 1] if "--shots" in sys.argv else None
    snap = overview.snapshot()
    index = review_sets.build(github=False)
    server = serve.Server(("127.0.0.1", 0), lambda *a, **k: Quiet(*a, directory=serve.ROOT, **k))
    server.identity, server.rate, server.lan = None, 0, False
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/overview.html"
    fails = []

    def check(what, ok):
        print(("ok   " if ok else "FAIL ") + what)
        if not ok:
            fails.append(what)

    def open_page(b, size, s):
        page = b.new_page(viewport=size)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        route(page, {"overview.json": s, "reports/review/index.json": index})
        page.goto(url)
        page.wait_for_function("() => window.overview && !document.querySelector('#ov-waiting').textContent.includes('counting')",
                               timeout=60000)
        return page, errors

    with sync_playwright() as p:
        b = gpu.launch(p)[0]
        for size in ({"width": 390, "height": 844}, {"width": 1280, "height": 900}):
            w = size["width"]
            page, errors = open_page(b, size, snap)
            heads = page.eval_on_selector_all("h2", "hs => hs.map(h => h.textContent)")
            order = ["Chats", "Heavy jobs", "Sites and data", "Waiting for you", "Sessions", "The board"]
            check(f"{w}: the sections in order: {heads}", [next((i for i, o in enumerate(order) if h.startswith(o)), -1) for h in heads] == [0, 1, 2, 3, 4, 5])
            signed = page.locator("#ov-chats .card").count()
            check(f"{w}: a card per signed session ({signed})", signed == len(snap.get("chats") or []))
            status = page.inner_text("#status")
            check(f"{w}: the snapshot's age and main's commit: {status!r}", status.startswith("updated") and snap["main"]["commit"][:7] in status)
            check(f"{w}: fresh, not red", page.get_attribute("#status", "class") == "dim")
            jobs = page.locator("#ov-heavy .card").count()
            check(f"{w}: a card per heavy job ({jobs})", jobs == len(snap["heavy"]["jobs"]))
            cards = page.locator("#ov-sessions .card").count()
            check(f"{w}: a card per session ({cards})", cards == len(snap["sessions"]))
            rows = page.locator("#ov-board .card").count()
            check(f"{w}: a card per board row ({rows})", rows == len(snap["board"]["rows"]))
            waiting = page.inner_text("#ov-waiting")
            prs = page.locator("#ov-prs li").count()
            check(f"{w}: every open PR listed, drafts too ({prs})", prs == len(snap["waiting"]["openPrs"])
                  and all(f"PR #{q['pr']}" in waiting and q["title"] in waiting for q in snap["waiting"]["openPrs"]))
            check(f"{w}: the review sets counted", "did not load" not in waiting and ("findings in" in waiting or "no findings wait" in waiting))
            for q in snap["waiting"]["questions"]:
                check(f"{w}: PR #{q['pr']}'s questions listed", f"PR #{q['pr']}" in waiting)
            check(f"{w}: no sideways scroll", page.evaluate("() => document.documentElement.scrollWidth <= innerWidth"))
            check(f"{w}: no page errors: {errors}", not errors)
            if shots:
                os.makedirs(shots, exist_ok=True)
                page.screenshot(path=os.path.join(shots, f"overview-{w}.png"), full_page=True)
            page.close()
        # an old snapshot, and text with markup in it
        old = copy.deepcopy(snap)
        old["time"] = time.time() - 20 * 60
        # (#729: an issue labelled needs-user says how many review cards wait for it; one with none says so)
        asked = next((s["waitsFor"] for s in index["sets"] if s["waitsFor"] and s["findings"] and not s.get("readBy")), None)
        old["waiting"]["needsUser"] = [{"number": 1, "title": EVIL}] + ([{"number": asked, "title": "Cards"}] if asked else [])
        old["board"]["rows"] = old["board"]["rows"][:1] + [{**old["board"]["rows"][0], "issueTitle": EVIL, "branch": EVIL}]
        # (#1473: the chats that signed their issue: one that waits for the maintainer with the app's link, one on a host
        # with its command, one whose link is no app's or https and whose title has markup; a question's chat)
        chat = {"agent": "claude", "machine": "pc", "title": "First screen (#1450)", "link": "claude://claude.ai/epitaxy/local_1", "branch": "1450-x",
                "issue": 1450, "issueTitle": "Welcome", "pr": {"number": 1468, "state": "OPEN", "draft": True}, "last": time.time() - 60,
                "stage": "you", "detail": "1 question in PR #1468", "questions": 1, "waits": "the night's matrix"}
        old["chats"] = [chat, {**chat, "agent": "codex", "machine": "host-b", "title": "Tram decisions", "link": None, "resume": "codex resume abc",
                               "stage": "job", "detail": "five lines (waiting)", "pr": None},
                        {**chat, "title": EVIL, "link": "javascript:window.pwned=1", "stage": "lapsed"}]
        old["waiting"]["questions"] = [{"pr": 1468, "title": "Greet new players (#1450)", "issue": 1450,
                                        "sections": [{"title": "Questions for the user", "items": ["Which day?"]}],
                                        "chat": {k: chat[k] for k in ("agent", "machine", "title", "link")}},
                                       {"pr": 1470, "title": "One request (#1254)", "issue": 1254,
                                        "sections": [{"title": "Questions for the user", "items": ["Where?"]}]}]
        page, errors = open_page(b, {"width": 390, "height": 844}, old)
        said = page.inner_text("#ov-chats")
        links = page.eval_on_selector_all("#ov-chats a.open", "as => as.map((a) => a.getAttribute('href'))")
        stages = page.eval_on_selector_all("#ov-chats .card", "cs => cs.map((c) => c.dataset.stage)")
        check(f"a chat by its title, machine, issue, PR and stage, the app's link alone a link: {links}, {stages}",
              links == ["claude://claude.ai/epitaxy/local_1"] and stages == ["you", "job", "lapsed"] and "Chats (2)" in said
              and all(x in said for x in ("First screen (#1450)", "waits for you", "claude on pc", "PR #1468 draft", "it says: the night's matrix",
                                          "Tram decisions", "codex on host-b", "codex resume abc", "waits for a job", "no PR yet")))
        check("the lapsed one folded, its markup text", page.locator("#ov-chats details .card").count() == 1 and page.locator("#ov-chats img").count() == 0)
        answer = page.inner_text("#ov-waiting")
        check("a question names the chat to answer in, and says so where none signed",
              "answer in First screen (#1450) on pc" in " ".join(answer.split()) and "no chat has signed this PR: answer on the PR" in answer
              and page.locator("#ov-waiting [data-answer='1468'] a.open").count() == 1)
        check("an old snapshot shows red, saying why", page.get_attribute("#status", "class") == "old"
              and "the build PC is off or its loop stopped" in page.inner_text("#status"))
        check("markup in the data stays text", page.locator("img").count() == 0 and EVIL in page.inner_text("#ov-waiting")
              and not page.evaluate("() => window.pwned"))
        cards = page.eval_on_selector_all("#ov-waiting [data-cards]", "es => es.map((e) => +e.dataset.cards)")
        check(f"each needs-user issue says how many cards wait for it ({cards})", cards[:1] == [0] and (not asked or (len(cards) == 2 and cards[1] > 0)))
        check("no page errors", not errors)
        page.close()
        # a running rebuild with its steps (#1142), beside a job with steps in its turn and one waiting
        now = time.time()
        made = copy.deepcopy(snap)
        base = {"root": "transport-game-9", "share": {"gb": 21.0, "cores": 12}, "gb": 4.2, "warn": "", "late": False, "steps": [],
                "expectFrom": "ticket", "t": now - 4000}
        made["heavy"]["jobs"] = [
            {**base, "what": "rebuild", "pid": 11, "state": "running", "since": now - 3600, "expect": 7200, "start": now - 3600,
             "finish": now + 3600, "kind": "rebuild.py --parallel",
             "progress": {"ran": 14, "skipped": 3, "failed": ["line17 build_line"],
                          "last": [{"where": "city", "step": "edge_cant", "secs": 41.6, "end": now - 900}],
                          "running": [{"step": "line9.bed_surface", "out": now - 20, "tail": EVIL, "expect": None, "since": now - 300, "least": True},
                                      {"step": "city_features", "out": now - 900, "tail": "400 of 900 shelters", "expect": 600.0,
                                       "since": now - 900, "least": False}]}},
            {**base, "what": "checks", "pid": 12, "state": "running", "since": now - 600, "expect": 300, "start": now - 600,
             "finish": now, "late": True, "kind": "x.py", "steps": [{"pid": 13, "what": "u3 of line 9"}]},
            {**base, "what": "later", "pid": 14, "state": "waiting", "since": now - 60, "expect": 300, "start": now + 3600,
             "finish": now + 3900, "kind": "x.py", "progress": None}]
        made["sites"] = [
            {"name": "test", "public": False, "url": "https://test.example/", "commit": "a" * 40, "tag": None, "subject": EVIL,
             "data": "2026-12-07c", "at": now - 7200, "files": 3367, "bytes": 912_000_000, "uploaded": 10, "uploadedBytes": 400_000,
             "deleted": 2, "check": "version.json without a login answers 401 protected", "from": "record",
             "failed": {"commit": "b" * 40, "at": now - 600}},
            {"name": "alpha", "public": True, "url": "https://alpha.example/", "commit": "c" * 40, "tag": "alpha-6", "subject": "A release",
             "data": "2026-11-18", "at": now - 9 * 86400, "files": None, "bytes": None, "uploaded": None, "uploadedBytes": None,
             "deleted": None, "check": None, "from": "version.json"}]
        made["store"] = {"data": {"id": "2026-12-07c", "when": "2026-12-08 06:41", "note": "batch M", "builtAt": "929b7e05",
                                  "files": 2667, "bytes": 818_000_000},
                         "sources": {"id": "2026-12-08a", "when": "2026-12-08 15:20", "note": "one more file", "files": 7441,
                                     "bytes": 12_144_000_000}}
        for size in ({"width": 390, "height": 844}, {"width": 1280, "height": 900}):
            w = size["width"]
            page, errors = open_page(b, size, made)
            test, alpha = page.inner_text("[data-site='test']"), page.inner_text("[data-site='alpha']")
            check(f"{w}: the test site's version, age, data, size and what went up", all(t in test for t in (
                "aaaaaaa", "2.0 h ago", "2026-12-07c", "912 MB, 3367 files", "10 files, 0.4 MB", "deleted 2", "401 protected")))
            check(f"{w}: its failed deploy said", "the last deploy failed" in test and "bbbbbbb" in test)
            check(f"{w}: the public site by its tag, its size not known yet", "alpha-6" in alpha and "ccccccc" in alpha
                  and "9 d ago" in alpha and "not known until its next deploy" in alpha and "public" in alpha)
            data, raw = page.inner_text("[data-store='Built data (main)']"), page.inner_text("[data-store='Source snapshot']")
            check(f"{w}: the built data's snapshot, date and size", all(t in data for t in ("2026-12-07c", "2026-12-08 06:41", "818 MB, 2667 files", "929b7e05")))
            check(f"{w}: the sources' snapshot, date and size", all(t in raw for t in ("2026-12-08a", "2026-12-08 15:20", "12.1 GB, 7441 files")))
            if shots:
                page.locator("#ov-sites").screenshot(path=os.path.join(shots, f"overview-sites-{w}.png"))
            text = page.inner_text("[data-job='11']")
            check(f"{w}: the rebuild's share of its expected time: 50 % of 2.0 h", "50 % of 2.0 h" in text)
            check(f"{w}: its steps ended and the failed one", "14 ran" in text and "3 skipped" in text and "failed: line17 build_line" in text)
            check(f"{w}: each running step with its last output and line", "line9.bed_surface" in text and "running at least 5 min" in text
                  and "no earlier run recorded" in text and "400 of 900 shelters" in text and "its last run took 10 min" in text
                  and "last output 15 min ago" in text)
            check(f"{w}: a step's own bar only where its start is known (150 % of 10 min)", "150 % of 10 min" in text
                  and page.locator("[data-job='11'] progress").count() == 2 and page.locator("[data-job='11'] progress.late").count() == 1)
            check(f"{w}: a log's line stays text", page.locator("img").count() == 0 and EVIL in text and not page.evaluate("() => window.pwned"))
            late = page.inner_text("[data-job='12']")
            check(f"{w}: a late job's bar is red, its steps named", "200 % of 5 min" in late and "in its turn: u3 of line 9" in late
                  and page.locator("[data-job='12'] progress.late").count() == 1)
            check(f"{w}: a waiting job has no bar", page.locator("[data-job='14'] progress").count() == 0)
            check(f"{w}: no sideways scroll", page.evaluate("() => document.documentElement.scrollWidth <= innerWidth"))
            check(f"{w}: no page errors: {errors}", not errors)
            if shots:
                page.locator("#ov-heavy").screenshot(path=os.path.join(shots, f"overview-heavy-{w}.png"))
            page.close()
        b.close()
    server.shutdown()
    print(f"{len(fails)} failed" if fails else "all passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    # (it prints main's commit title: #871's "ř" stopped it on a cp1252 pipe, as overview.py reconfigures for, #891)
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
