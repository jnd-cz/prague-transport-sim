# SPDX-License-Identifier: AGPL-3.0-or-later
"""Chromium's WebGL on the machine's GPU where it has one, else in software (#411).

    from gpu import launch
    browser, renderer = launch(pw)                 # headless, on the GPU when WebGL names a real adapter
    browser, renderer = launch(pw, gpu=False)      # SwiftShader, the software path
    browser = in_english(pw.firefox.launch())      # a browser launched another way: its pages in English too

What draws pictures takes the GPU: tools/shot.py, the mirror's screenshots, tools/frametime.py's headless test. A
headless Chromium can use the GPU (ANGLE on Direct3D 11): 60 frames of a heavy full-screen draw took 0.28 s on the
dev PC's Intel Arc A770 and 47.5 s on SwiftShader, which Playwright's headless Chromium uses unless told otherwise.
On Linux ANGLE reaches the GPU through Vulkan, then through OpenGL on EGL (`backends`): on a laptop with an NVIDIA
card beside Intel's chip the first names the card, the second the chip; neither needs a display. In software the
city's page tests timed out there (test_city_programs.py after 10 min, 2026-12-28).

TRAM_GPU names the backends to try instead, in order, for a machine with two GPUs: `TRAM_GPU=gl-egl` (there: Intel's
chip), `TRAM_GPU=vulkan` (the card), `TRAM_GPU=software`. Which GPU a backend reaches is the system's: Vulkan's first
device, OpenGL's default vendor. `gl` is OpenGL through GLX, which NVIDIA's PRIME offload variables turn to the card
(`prime-run`, or __NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia). A window (headless=False) on Linux
needs more than the backend's name (WINDOW): on Vulkan alone, or on Wayland's own surface, WebGL names the card and
then loses its context, so `renderer` draws a pixel and reads it back.
The checks (tools/headless.py) draw nothing at all. Where the GPU path gives no real adapter (another system, no
GPU, a session without one), it falls back to SwiftShader and says so: pictures from either are compared only with
pictures taken the same way.

The pages are in English unless they ask for another `locale=`. A browser takes the system's language otherwise, and
the game follows it (src/i18n.js): a check of an English text failed on a Czech Linux. The locale is Playwright's, the
same on every system: Chromium reads LANGUAGE on Linux, the display language on Windows.
"""
from functools import partial
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import page_start  # noqa: E402

SOFTWARE = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]



KNOWN = ("d3d11", "vulkan", "gl-egl", "gl")
# what a window on Linux needs beside the backend's name: Vulkan for the compositor too, and X11's surface (XWayland)
WINDOW = {"vulkan": ["--enable-features=Vulkan,DefaultANGLEVulkan,VulkanFromANGLE", "--ozone-platform=x11"],
          "gl": ["--ozone-platform=x11"]}


def backends(headless=True):
    """ANGLE's backends that reach a GPU on this system, in the order tried: TRAM_GPU's where it is set ("software":
    none). A window on Linux takes Vulkan only where X11 is there to show it."""
    asked = os.environ.get("TRAM_GPU", "").replace(" ", "").lower()
    if asked:
        names = tuple(n for n in asked.split(",") if n not in ("software", "swiftshader"))
        if unknown := [n for n in names if n not in KNOWN]:
            raise SystemExit(f"TRAM_GPU={asked}: unknown {', '.join(unknown)} (one or more of {', '.join(KNOWN)}, or software)")
        return names
    if sys.platform == "win32":
        return ("d3d11",)
    if sys.platform.startswith("linux"):
        return ("vulkan", "gl-egl") if headless or os.environ.get("DISPLAY") else ("gl-egl",)
    return ()


def hardware(backend, headless=True):
    more = [] if headless or not sys.platform.startswith("linux") else WINDOW.get(backend, [])
    return [f"--use-angle={backend}", "--ignore-gpu-blocklist", "--enable-gpu-rasterization", *more]


def args(headless=True):
    """The first backend's switches, for a browser launched another way (tools/headless.py --gpu): no next one is tried."""
    first = backends(headless)
    return hardware(first[0], headless) if first else list(SOFTWARE)


HARDWARE = args(headless=False) if backends(headless=False) else hardware("d3d11")  # (a window's)


LOCALE = "en-US"

RENDERER = """async () => {
  const gl = document.createElement('canvas').getContext('webgl2') || document.createElement('canvas').getContext('webgl');
  if (!gl) return null;
  // (a context that is lost at once, or after its first frames, draws nothing: no renderer)
  for (let i = 0; i < 3; i++) {
    const px = new Uint8Array(4);
    gl.clearColor(1, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
    if (gl.isContextLost() || px[0] !== 255 || px[1] !== 0) return null;
    await new Promise((next) => setTimeout(next, 150));
  }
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


def launch(pw, headless=True, gpu=True, args=(), quiet=False, **kw):
    """(browser, its WebGL renderer): on the GPU when asked and WebGL names a real adapter there, else SwiftShader.
    `kw`: Playwright's other launch options. The waits of its pages end when a page says it cannot start
    (tools/page_start.py, #1590)."""
    page_start.watch()
    tried = backends(headless) if gpu else ()
    name = None
    for backend in tried:
        browser = in_english(pw.chromium.launch(headless=headless, args=[*hardware(backend, headless), *args], **kw))
        name = renderer(browser)
        if not software(name):
            return browser, name
        browser.close()
    if tried and not quiet:
        print(f"note: no GPU for WebGL ({name or 'no WebGL'}): drawing in software (SwiftShader)", flush=True)
    browser = in_english(pw.chromium.launch(headless=headless, args=[*SOFTWARE, *args], **kw))
    return browser, renderer(browser)


def window(pw, args=(), **kw):
    """A visible browser for a measurement with `args` alone on Windows, as these tools always had it (Direct3D 11 is
    Chromium's own choice there); elsewhere on the GPU `launch` finds, where Chromium's own is the first OpenGL."""
    if sys.platform == "win32":
        return in_english(pw.chromium.launch(headless=False, args=list(args), **kw))
    return launch(pw, headless=False, args=args, **kw)[0]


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
