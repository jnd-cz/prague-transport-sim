# SPDX-License-Identifier: AGPL-3.0-or-later
"""tools/gpu.py: WebGL on the GPU where there is one, else SwiftShader: python -P -E tools/test_gpu.py."""
import faulthandler
import os
from pathlib import Path
import sys
import unittest
import unittest.mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402


class Launch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        faulthandler.dump_traceback_later(300, exit=True)
        cls.pw = sync_playwright().start()

    @classmethod
    def tearDownClass(cls):
        cls.pw.stop()
        faulthandler.cancel_dump_traceback_later()

    def test_runner_sees_the_same_browser_and_renderer(self):
        import check_runs
        browser, name = gpu.launch(self.pw, quiet=True)
        try:
            expected = [browser.version, name]
        finally:
            browser.close()
        self.assertEqual(check_runs.browser_identity(), expected)

    def test_software_is_swiftshader(self):
        browser, name = gpu.launch(self.pw, gpu=False)
        browser.close()
        self.assertIn("SwiftShader", name)

    def test_gpu_or_the_software_fallback_has_webgl(self):
        browser, name = gpu.launch(self.pw, quiet=True)
        try:
            self.assertIsNotNone(name)
            # (on a machine with a GPU a real adapter: Windows e.g. ANGLE (Intel, Intel(R) Arc(TM) A770 ... D3D11),
            # Linux ANGLE (NVIDIA, Vulkan 1.4 (NVIDIA GeForce RTX 4070 ...)) or ANGLE (Intel, Mesa Intel(R) ... OpenGL ES 3.2))
            print(f"\n    WebGL: {name}")
        finally:
            browser.close()


    def test_a_renderer_on_the_processor_is_software_under_any_name(self):
        for name in (None, "", "ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver)",
                     "ANGLE (Mesa, llvmpipe (LLVM 19.1.7 256 bits), OpenGL ES 3.2)", "ANGLE (Mesa, Vulkan 1.3 (llvmpipe (LLVM 19.1.7, 256 bits)), lavapipe)"):
            self.assertTrue(gpu.software(name), name)
        for name in ("ANGLE (Intel, Intel(R) Arc(TM) A770 Graphics (0x000056A0) Direct3D11 vs_5_0 ps_5_0, D3D11)",
                     "ANGLE (NVIDIA, Vulkan 1.4.357 (NVIDIA NVIDIA GeForce RTX 4070 Laptop GPU (0x00002860)), NVIDIA)",
                     "ANGLE (Intel, Mesa Intel(R) Iris(R) Xe Graphics (RPL-P), OpenGL ES 3.2)"):
            self.assertFalse(gpu.software(name), name)

    def test_each_system_has_its_backends_and_a_window_its_own(self):
        linux, windows, mac = (unittest.mock.patch.object(gpu.sys, "platform", p) for p in ("linux", "win32", "darwin"))
        with unittest.mock.patch.dict(os.environ, {"DISPLAY": ":1"}):
            os.environ.pop("TRAM_GPU", None)
            with windows:
                self.assertEqual((gpu.backends(), gpu.backends(headless=False)), (("d3d11",), ("d3d11",)))
                self.assertEqual(gpu.hardware("d3d11", headless=False), gpu.hardware("d3d11"))  # (a window's as before)
                self.assertEqual(gpu.args(headless=False), ["--use-angle=d3d11", "--ignore-gpu-blocklist", "--enable-gpu-rasterization"])
            with linux:
                self.assertEqual((gpu.backends(), gpu.backends(headless=False)), (("vulkan", "gl-egl"), ("vulkan", "gl-egl")))
                self.assertEqual(gpu.hardware("vulkan")[0], "--use-angle=vulkan")
                self.assertNotIn("--ozone-platform=x11", gpu.hardware("vulkan"))
                # (a window on Vulkan: the compositor on Vulkan too and X11's surface, or its context is lost)
                self.assertEqual(gpu.hardware("vulkan", headless=False)[3:], gpu.WINDOW["vulkan"])
                self.assertEqual(gpu.hardware("gl-egl", headless=False), gpu.hardware("gl-egl"))
                self.assertEqual(gpu.args(headless=False)[0], "--use-angle=vulkan")
                del os.environ["DISPLAY"]  # (Wayland alone: no X11 to show Vulkan's window)
                self.assertEqual((gpu.backends(), gpu.backends(headless=False)), (("vulkan", "gl-egl"), ("gl-egl",)))
            with mac:
                self.assertEqual((gpu.backends(), gpu.args()), ((), gpu.SOFTWARE))

    def test_tram_gpu_names_the_backends_to_try(self):
        for asked, names in (("gl-egl", ("gl-egl",)), ("Vulkan, gl", ("vulkan", "gl")), ("software", ()), ("gl-egl,software", ("gl-egl",))):
            with unittest.mock.patch.dict(os.environ, {"TRAM_GPU": asked}):
                self.assertEqual((gpu.backends(), gpu.backends(headless=False)), (names, names), asked)
        with unittest.mock.patch.dict(os.environ, {"TRAM_GPU": "software"}):
            self.assertEqual(gpu.args(), gpu.SOFTWARE)
        with unittest.mock.patch.dict(os.environ, {"TRAM_GPU": "nvidia"}), self.assertRaises(SystemExit) as e:
            gpu.backends()
        self.assertIn("unknown nvidia", str(e.exception))

    def test_a_window_is_as_it_was_on_windows_and_on_the_gpu_found_elsewhere(self):
        pw = unittest.mock.MagicMock()
        with unittest.mock.patch.object(gpu.sys, "platform", "win32"):
            gpu.window(pw, args=["--disable-gpu-vsync"])
        self.assertEqual(pw.chromium.launch.call_args.kwargs, {"headless": False, "args": ["--disable-gpu-vsync"]})
        pw = unittest.mock.MagicMock()
        with unittest.mock.patch.object(gpu.sys, "platform", "linux"), unittest.mock.patch.dict(os.environ, {"TRAM_GPU": "vulkan"}), \
                unittest.mock.patch.object(gpu, "renderer", return_value="ANGLE (NVIDIA, Vulkan 1.4 (NVIDIA GeForce RTX 4070), NVIDIA)"):
            gpu.window(pw, args=["--disable-gpu-vsync"], slow_mo=5)
        self.assertEqual(pw.chromium.launch.call_args.kwargs,
                         {"headless": False, "args": [*gpu.hardware("vulkan"), *gpu.WINDOW["vulkan"], "--disable-gpu-vsync"], "slow_mo": 5})

    def test_the_next_backend_is_tried_then_software(self):
        names = iter([None, "ANGLE (Mesa, llvmpipe (LLVM 19.1.7 256 bits), OpenGL ES 3.2)", "SwiftShader"])
        pw = unittest.mock.MagicMock()
        with unittest.mock.patch.object(gpu, "backends", return_value=("vulkan", "gl-egl")), \
                unittest.mock.patch.object(gpu, "renderer", side_effect=lambda b: next(names)):
            _, name = gpu.launch(pw, quiet=True)
        self.assertEqual(name, "SwiftShader")
        self.assertEqual([c.kwargs["args"][0] for c in pw.chromium.launch.call_args_list],
                         ["--use-angle=vulkan", "--use-angle=gl-egl", "--use-angle=swiftshader"])
        self.assertEqual(pw.chromium.launch.return_value.close.call_count, 2)

    def test_pages_are_in_english_on_a_system_in_any_language(self):
        said = "() => [navigator.language, Intl.DateTimeFormat().resolvedOptions().locale]"
        for lang in ("cs", "de", "tr", "en-GB"):
            # (the system's language as Chromium reads it: LANGUAGE on Linux, --lang on Windows)
            browser = gpu.in_english(self.pw.chromium.launch(args=[f"--lang={lang}"], env={**os.environ, "LANGUAGE": lang.replace("-", "_")}))
            try:
                with self.subTest(lang=lang):
                    if sys.platform.startswith("linux"):  # (the case is real: a page left to the system speaks its language)
                        self.assertEqual(browser.new_page(locale=None).evaluate(said)[0], lang)
                    self.assertEqual(browser.new_page().evaluate(said), ["en-US", "en-US"])
                    self.assertEqual(browser.new_context().new_page().evaluate(said), ["en-US", "en-US"])
                    self.assertEqual(browser.new_page(locale="cs-CZ").evaluate(said), ["cs-CZ", "cs-CZ"])
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
