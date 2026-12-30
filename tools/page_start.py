# SPDX-License-Identifier: AGPL-3.0-or-later
"""A page that cannot start ends the wait for it (#1590).

A tool opens the game and waits for its menu, its ride or its review with page.wait_for_function. When a file is lost the
page says "Cannot start" with the reason, and the wait went on to its limit, 180 to 600 s, and said only that it timed out.
watch() makes every such wait of the process look at the loading screen as it goes: a page that says it cannot start ends
the wait within LOOK s with the screen's words, the requests that failed and the page's errors; a wait that reaches its
limit names what the screen showed and the requests still without an answer.

tools/gpu.py launch() calls it, so a tool that takes its browser there has it without a word more. Another tool:
page_start.watch() before it opens its page. A wait that reads the loading screen itself (loadPct, loadStep: a test of that
very message) is left as it is, and so is one whose expression waits by itself (async, a promise).
"""
import json
import time
import weakref

LOOK = 5.0  # s between two looks at the loading screen
CANNOT = ("Cannot start", "Nelze spustit")  # src/i18n.js load.cannot, src/boot.js
SCREEN = """() => JSON.stringify({ title: document.getElementById('loadPct')?.textContent?.trim() ?? '',
  step: document.getElementById('loadStep')?.textContent?.trim() ?? '', shown: !!document.getElementById('loading')?.checkVisibility?.() })"""
MOST = 4  # requests and errors named
REQUESTS = weakref.WeakKeyDictionary()  # page -> {"open": {request: address}, "failed": [address (why)]} (follow)


def left_alone(expression):
    """Whether a wait is not cut into looks: it reads the loading screen itself, or one look could end it halfway."""
    return any(w in expression for w in ("loadPct", "loadStep", "async", "await", "Promise"))


def named(items):
    """The first few of a list, each once, and how many more."""
    items = list(dict.fromkeys(items))
    return "; ".join(items[:MOST]) + (f"; and {len(items) - MOST} more" if len(items) > MOST else "")


def follow(page):
    """Keeps a page's requests from its opening on: those without an answer and those that failed. (Playwright's own list ends
    at the last hundred, and a line game asks for more than five hundred files.) What the page gave up itself is no fault."""
    known = page in REQUESTS
    asked = REQUESTS.setdefault(page, {})
    asked.update(open={}, failed=[])
    if known:
        return
    page.on("request", lambda q: asked["open"].__setitem__(q, q.url.split("?")[0]))
    page.on("requestfinished", lambda q: asked["open"].pop(q, None))

    def failed(q):
        url = asked["open"].pop(q, None)
        if url and q.failure and "ABORTED" not in q.failure:
            asked["failed"].append(f"{url} ({q.failure})")
    page.on("requestfailed", failed)


def story(page, screen):
    """What the page shows, its requests and its errors, in a line."""
    said, asked = [], REQUESTS.get(page, {"open": {}, "failed": []})
    if screen["title"] in CANNOT or screen["shown"] and screen["title"]:
        said.append(f'the loading screen: "{" · ".join(t for t in (screen["title"], screen["step"]) if t)}"')
    if asked["failed"]:
        said.append(f"failed: {named(asked['failed'])}")
    if asked["open"] and screen["title"] not in CANNOT:
        said.append(f"without an answer: {named(asked['open'].values())}")
    if errors := page.page_errors() if hasattr(page, "page_errors") else []:  # (an older Playwright keeps none)
        said.append(f"page errors: {named(str(e).splitlines()[0][:200] for e in errors)}")
    return "; ".join(said)


def watch():
    """Every page.wait_for_function of this process looks at the loading screen as it waits. Once is enough."""
    from playwright.sync_api import Error, Page, TimeoutError
    plain, opened = Page.wait_for_function, Page.goto
    if getattr(plain, "looks", False):
        return

    def look(page):
        try:  # (a page whose thread is busy answers nothing: its wait goes on)
            return json.loads(plain(page, SCREEN, timeout=2000).json_value())
        except Error:
            return None

    def wait_for_function(self, expression, *, arg=None, timeout=None, polling=None):
        limit = self._impl_obj._timeout_settings.timeout(timeout) if timeout is None else timeout
        if not isinstance(limit, (int, float)) or 0 < limit <= LOOK * 1000 or left_alone(expression):
            return plain(self, expression, arg=arg, timeout=timeout, polling=polling)
        end = time.monotonic() + limit / 1000 if limit else float("inf")
        while True:
            left = end - time.monotonic()
            try:
                return plain(self, expression, arg=arg, timeout=max(1, min(LOOK, left) * 1000), polling=polling)
            except TimeoutError as e:
                over = left <= LOOK
                screen = look(self)
                if screen and screen["title"] in CANNOT:
                    raise TimeoutError(f"the page cannot start: {story(self, screen)}") from e
                if over:
                    more = story(self, screen) if screen else "the page answers nothing: its thread is busy"
                    raise TimeoutError(f"Page.wait_for_function: Timeout {limit:.0f}ms exceeded.{f' {more}' if more else ''}") from None

    def goto(self, url, **how):
        follow(self)
        return opened(self, url, **how)
    wait_for_function.looks = True
    Page.wait_for_function, Page.goto = wait_for_function, goto
