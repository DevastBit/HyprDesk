import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import desktop_utilities as utilities
from module_manager import ModuleError


class DesktopUtilitiesTests(unittest.TestCase):
    def test_clipboard_read_uses_wayland_tool(self):
        with patch.object(utilities.shutil, "which", return_value="/usr/bin/wl-paste"), patch.object(
            utilities, "_run", return_value=type("Result", (), {"stdout": "sample"})()
        ) as run:
            self.assertEqual(utilities.clipboard_read(), "sample")
        run.assert_called_once_with(["wl-paste", "--no-newline"], timeout=5)

    def test_clipboard_copy_passes_text_without_shell(self):
        with patch.object(utilities.shutil, "which", return_value="/usr/bin/wl-copy"), patch.object(
            utilities, "_run"
        ) as run:
            utilities.clipboard_copy("hello")
        run.assert_called_once_with(["wl-copy"], input_text="hello", timeout=5)

    def test_clipboard_size_limit(self):
        with patch.object(utilities.shutil, "which", return_value="/usr/bin/wl-copy"):
            with self.assertRaises(ModuleError):
                utilities.clipboard_copy("x" * 1_000_001)

    def test_screenshot_creates_unique_target_in_pictures(self):
        with tempfile.TemporaryDirectory() as home:
            with patch.dict(os.environ, {"HOME": home, "XDG_PICTURES_DIR": ""}, clear=False), patch.object(
                utilities.shutil, "which", return_value="/usr/bin/grim"
            ), patch.object(utilities, "_run") as run, patch.object(
                utilities, "_timestamp_filename", return_value="hyprdesk-20261204-160000.png"
            ):
                target = utilities.screenshot_directory() / "hyprdesk-20261204-160000.png"
                run.side_effect = lambda args, **kwargs: (
                    target.write_bytes(b"png") or type("Result", (), {"stdout": ""})()
                )
                result = utilities.take_screenshot()
                self.assertEqual(result, target)
                self.assertTrue(result.is_file())

    def test_region_screenshot_uses_slurp_selection(self):
        with tempfile.TemporaryDirectory() as home:
            with patch.dict(os.environ, {"HOME": home, "XDG_PICTURES_DIR": ""}, clear=False), patch.object(
                utilities.shutil, "which", return_value="/usr/bin/tool"
            ), patch.object(
                utilities, "_timestamp_filename", return_value="hyprdesk-20261204-160000.png"
            ), patch.object(utilities, "_run") as run:
                target = utilities.screenshot_directory() / "hyprdesk-20261204-160000.png"
                def fake_run(args, **kwargs):
                    if args[0] == "slurp":
                        return type("Result", (), {"stdout": "10,20 300x200"})()
                    target.write_bytes(b"png")
                    return type("Result", (), {"stdout": ""})()
                run.side_effect = fake_run
                result = utilities.take_screenshot(region=True)
                self.assertEqual(result, target)
                self.assertEqual(run.call_args_list[0].args[0], ["slurp", "-f", "%x,%y %wx%h"])
                self.assertEqual(run.call_args_list[1].args[0][-3:], ["-g", "10,20 300x200", str(target)])

    def test_screenshot_does_not_overwrite_existing_file(self):
        with tempfile.TemporaryDirectory() as home:
            with patch.dict(os.environ, {"HOME": home, "XDG_PICTURES_DIR": ""}, clear=False), patch.object(
                utilities.shutil, "which", return_value="/usr/bin/grim"
            ), patch.object(
                utilities, "_timestamp_filename", return_value="hyprdesk-20261204-160000.png"
            ), patch.object(utilities, "_run") as run:
                directory = utilities.screenshot_directory()
                directory.mkdir(parents=True)
                original = directory / "hyprdesk-20261204-160000.png"
                original.write_bytes(b"original")
                target = directory / "hyprdesk-20261204-160000-1.png"
                run.side_effect = lambda args, **kwargs: (
                    target.write_bytes(b"png") or type("Result", (), {"stdout": ""})()
                )
                result = utilities.take_screenshot()
                self.assertEqual(result, target)
                self.assertEqual(original.read_bytes(), b"original")


if __name__ == "__main__":
    unittest.main()
