import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import display_settings as settings
from module_manager import ModuleError


class DisplaySettingsTests(unittest.TestCase):
    def test_validates_available_mode_and_renders_lua(self):
        monitor = {"name":"DP-1","available_modes":["1920x1080@144.00Hz"]}
        with patch.object(settings, "list_monitors", return_value=[monitor]):
            rule = settings._validate({"output":"DP-1","mode":"1920x1080@144.00Hz",
                "position":"0x0","scale":1.25,"transform":1,"vrr":2,"bitdepth":10,"cm":"wide"})
        rendered = settings._render({"DP-1":rule})
        self.assertIn('hl.monitor({ output = "DP-1"', rendered)
        self.assertIn('mode = "1920x1080@144"', rendered)
        self.assertIn("bitdepth = 10", rendered)
        self.assertIn('cm = "wide"', rendered)

    def test_rejects_unavailable_modes_and_invalid_values(self):
        monitor = {"name":"DP-1","available_modes":["1920x1080@60Hz"]}
        with patch.object(settings, "list_monitors", return_value=[monitor]):
            with self.assertRaises(ModuleError):
                settings._validate({"output":"DP-1","mode":"3840x2160@120"})
            with self.assertRaises(ModuleError):
                settings._validate({"output":"DP-1","scale":9})
            with self.assertRaises(ModuleError):
                settings._validate({"output":"DP-1","position":"0; os.execute()"})

    def test_save_and_delete_managed_display_rule(self):
        original = "-- user config\n"
        rule = {"output":"DP-1","mode":"preferred","position":"auto","scale":1}
        with patch.object(settings, "list_monitors", return_value=[{"name":"DP-1","available_modes":[]}]), patch.object(
            settings, "read_config", return_value=original
        ), patch.object(settings, "save_config", return_value=Path("backup.bak")) as save:
            self.assertEqual(settings.save_display_rule(rule), "backup.bak")
        config = save.call_args.args[0]
        self.assertIn(settings.BEGIN, config)
        with patch.object(settings, "read_config", return_value=config), patch.object(
            settings, "save_config", return_value=Path("backup2.bak")
        ) as save:
            self.assertEqual(settings.delete_display_rule("DP-1"), "backup2.bak")
        self.assertNotIn("hl.monitor", save.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
