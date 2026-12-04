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
            with patch.dict(os.environ, {"HOME": home}, clear=False), patch.object(
                utilities.shutil, "which", return_value="/usr/bin/grim"
            ), patch.object(utilities, "_run") as run, patch.object(
                utilities.datetime, "now"
            ) as now:
                now.return_value.strftime.return_value = "hyprdesk-20261204-160000.png"
                target = utilities.screenshot_directory() / "hyprdesk-20261204-160000.png"
                run.side_effect = lambda args, **kwargs: (
                    target.write_bytes(b"png") or type("Result", (), {"stdout": ""})()
                )
                result = utilities.take_screenshot()
                self.assertEqual(result, target)
                self.assertTrue(result.is_file())


if __name__ == "__main__":
    unittest.main()
