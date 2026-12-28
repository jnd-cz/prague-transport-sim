# SPDX-License-Identifier: AGPL-3.0-or-later
"""Chromium's WebGL on the machine's GPU where it has one, else in software (#411).

    from gpu import launch
    browser, renderer = launch(pw)                 # headless, on the GPU when WebGL names a real adapter
    browser, renderer = launch(pw, gpu=False)      # SwiftShader, the software path
    browser = in_english(pw.firefox.launch())      # a browser launched another way: its pages in English too

What draws pictures takes the GPU: tools/shot.py, the mirror's screenshots, tools/frametime.py's headless test. A
headless Chromium can use the GPU (ANGLE on Direct3D 11): 60 frames of a heavy full-screen draw took 0.28 s on the
dev PC's Intel Arc A770 and 47.5 s on SwiftShader, which Playwright's headless Chromium uses unless told otherwise.
On Linux ANGLE reaches the GPU through Vulkan, then through OpenGL on EGL (BACKENDS): on a laptop with an NVIDIA
card beside Intel's chip the first names the card, the second the chip; neither needs a display. In software the
city's page tests timed out there (test_city_programs.py after 10 min, 2026-12-28).
The checks (tools/headless.py) draw nothing at all. Where the GPU path gives no real adapter (another system, no
GPU, a session without one), it falls back to SwiftShader and says so: pictures from either are compared only with
pictures taken the same way.

The pages are in English unless they ask for another `locale=`. A browser takes the system's language otherwise, and
the game follows it (src/i18n.js): a check of an English text failed on a Czech Linux. The locale is Playwright's, the
same on every system: Chromium reads LANGUAGE on Linux, the display language on Windows.
"""
from functools import partial
import sys

SOFTWARE = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]



def backends(headless=True):
    """ANGLE's backends that reach a GPU on this system, in the order tried. A window on Linux takes OpenGL alone: its
    WebGL names no renderer on Vulkan."""
    if sys.platform == "win32":
        return ("d3d11",)
    if sys.platform.startswith("linux"):
        return ("vulkan", "gl-egl") if headless else ("gl-egl",)
    return ()


def hardware(backend):
    return [f"--use-angle={backend}", "--ignore-gpu-blocklist", "--enable-gpu-rasterization"]


HARDWARE = hardware((backends(headless=False) or ("d3d11",))[0])  # (a window's, and tools/headless.py --gpu)
LOCALE = "en-US"

RENDERER = """() => {
  const gl = document.createElement('canvas').getContext('webgl2') || document.createElement('canvas').getContext('webgl');
  if (!gl) return null;
  const ext = gl.getExtension('WEBGL_debug_renderer_info');
  return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
}"""


def in_english(browser):
    """The browser, its new pages and contexts in English where the caller names no `locale` (None: the system's)."""
    for name in ("new_context", "new_page"):
        setattr(browser, name, partial(getattr(browser, name), locale=LOCALE))
    return browser


def renderer(browser):
    """The WebGL renderer a page of this browser reports (None without WebGL)."""
    page = browser.new_page()
    try:
        return page.evaluate(RENDERER)
    finally:
        page.close()


def software(name):
    """Whether WebGL's renderer is none or one that draws on the processor (Mesa's llvmpipe and softpipe too)."""
    return not name or any(s in name.lower() for s in ("swiftshader", "llvmpipe", "softpipe", "lavapipe"))


def launch(pw, headless=True, gpu=True, args=(), quiet=False):
    """(browser, its WebGL renderer): on the GPU when asked and WebGL names a real adapter there, else SwiftShader."""
    tried = backends(headless) if gpu else ()
    for backend in tried:
        browser = in_english(pw.chromium.launch(headless=headless, args=[*hardware(backend), *args]))
        name = renderer(browser)
        if not software(name):
            return browser, name
        browser.close()
    if tried and not quiet:
        print(f"note: no GPU for WebGL ({name or 'no WebGL'}): drawing in software (SwiftShader)", flush=True)
    browser = in_english(pw.chromium.launch(headless=headless, args=[*SOFTWARE, *args]))
    return browser, renderer(browser)


if __name__ == "__main__" and sys.argv[1:] == ["--identity"]:
    # A test_all child inside the page tests' exclusive turn (#1385). Its parent runs with -I.
    import json
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser, name = launch(pw, quiet=True)
        try:
            print(json.dumps([browser.version, name] if name else None))
        finally:
            browser.close()
