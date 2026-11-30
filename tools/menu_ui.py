# SPDX-License-Identifier: AGPL-3.0-or-later
"""The game menu's controls from a page test or a tool (#896): the menu is in tabs, and Playwright acts only on a
control it can see, so each of these opens the control's tab first (src/menu.js window.menu.reveal), then acts.
A control outside the tabs (Start, Help, the tabs themselves) is acted on as it is."""


def reveal(page, selector):
    """Open the menu tab the control is in (nothing where the page has no tabbed menu)."""
    page.evaluate("(s) => window.menu?.reveal(s)", selector)


def select(page, selector, *args, **kw):
    reveal(page, selector)
    return page.select_option(selector, *args, **kw)


def check(page, selector, **kw):
    reveal(page, selector)
    page.check(selector, **kw)


def uncheck(page, selector, **kw):
    reveal(page, selector)
    page.uncheck(selector, **kw)


def click(page, selector, **kw):
    reveal(page, selector)
    page.click(selector, **kw)
