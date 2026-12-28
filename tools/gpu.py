# SPDX-License-Identifier: AGPL-3.0-or-later
"""Chromium's WebGL on the machine's GPU where it has one, else in software (#411).

    from gpu import launch
    browser, renderer = launch(pw)                 # headless, on the GPU when WebGL names a real adapter
    browser, renderer = launch(pw, gpu=False)      # SwiftShader, the software path

What draws pictures takes the GPU: tools/shot.py, the mirror's screenshots, tools/frametime.py's headless test. A
headless Chromium can use the GPU (ANGLE on Direct3D 11): 60 frames of a heavy full-screen draw took 0.28 s on the
dev PC's Intel Arc A770 and 47.5 s on SwiftShader, which Playwright's headless Chromium uses unless told otherwise.
The checks (tools/headless.py) draw nothing at all. Where the GPU path gives no real adapter (another system, no
GPU, a session without one), it falls back to SwiftShader and says so: pictures from either are compared only with
pictures taken the same way.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import page_start  # noqa: E402

SOFTWARE = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
HARDWARE = ["--use-angle=d3d11", "--ignore-gpu-blocklist", "--enable-gpu-rasterization"]

RENDERER = """() => {
  const gl = document.createElement('canvas').getContext('webgl2') || document.createElement('canvas').getContext('webgl');
  if (!gl) return null;
  const ext = gl.getExtension('WEBGL_debug_renderer_info');
  return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
}"""


def renderer(browser):
    """The WebGL renderer a page of this browser reports (None without WebGL)."""
    page = browser.new_page()
    try:
        return page.evaluate(RENDERER)
    finally:
        page.close()


def software(name):
    return name is None or "SwiftShader" in name


def launch(pw, headless=True, gpu=True, args=(), quiet=False):
    """(browser, its WebGL renderer): on the GPU when asked and WebGL names a real adapter there, else SwiftShader. The waits
    of its pages end when a page says it cannot start (tools/page_start.py, #1590)."""
    page_start.watch()
    if gpu and sys.platform == "win32":
        browser = pw.chromium.launch(headless=headless, args=[*HARDWARE, *args])
        name = renderer(browser)
        if not software(name):
            return browser, name
        browser.close()
        if not quiet:
            print(f"note: no GPU for WebGL ({name or 'no WebGL'}): drawing in software (SwiftShader)", flush=True)
    browser = pw.chromium.launch(headless=headless, args=[*SOFTWARE, *args])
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
