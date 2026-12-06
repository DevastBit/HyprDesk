import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import hyprland_controls as controls
from module_manager import ModuleError


class HyprlandControlsTests(unittest.TestCase):
    def test_option_allowlist_and_ranges(self):
        self.assertEqual(controls._coerce("general.gaps_in", 12), 12)
        self.assertEqual(controls._coerce("decoration.active_opacity", 0.75), 0.75)
        self.assertIs(controls._coerce("animations.enabled", False), False)
        self.assertEqual(controls._coerce("input.accel_profile", "flat"), "flat")
        self.assertEqual(controls._coerce("input.accel_profile", "custom"), "custom")
        self.assertEqual(controls._coerce("input.sensitivity", -0.4), -0.4)
        self.assertEqual(controls._coerce("input.follow_mouse", 2), 2)
        self.assertEqual(controls._coerce("gestures.workspace_swipe_cancel_ratio", 0.65), 0.65)
        self.assertEqual(controls._coerce("gestures.workspace_swipe_distance", 450), 450)
        self.assertEqual(controls._coerce("general.snap.window_gap", 18), 18)
        self.assertIs(controls._coerce("general.resize_on_border", True), True)
        for option, value in (
            ("general.gaps_in", 101),
            ("general.border_size", -1),
            ("decoration.active_opacity", 1.1),
            ("animations.enabled", "yes"),
            ("input.accel_profile", "invalid"),
            ("input.sensitivity", 1.5),
            ("input.repeat_delay", 2001),
            ("gestures.workspace_swipe_cancel_ratio", 1.2),
            ("gestures.workspace_swipe_distance", 2001),
            ("general.snap.monitor_gap", 101),
            ("general.extend_border_grab_area", 101),
            ("not.real.option", 1),
        ):
            with self.subTest(option=option, value=value):
                with self.assertRaises((ModuleError, KeyError)):
                    if option in controls.OPTIONS:
                        controls._coerce(option, value)
                    else:
                        controls.save_settings({option: value})

    def test_rendered_block_groups_nested_options(self):
        block = controls._render_block({
            "general.gaps_in": 8,
            "decoration.blur.enabled": False,
            "animations.enabled": True,
            "input.touchpad.natural_scroll": True,
            "input.accel_profile": "flat",
            "gestures.workspace_swipe_forever": True,
        })
        self.assertIn("general = {\n    gaps_in = 8,", block)
        self.assertIn("decoration = {\n    blur = {\n        enabled = false,", block)
        self.assertIn("animations = {\n    enabled = true,", block)
        self.assertIn("input = {\n    touchpad = {\n        natural_scroll = true,", block)
        self.assertIn('accel_profile = "flat"', block)
        self.assertTrue(block.endswith(controls.END_MARKER + "\n"))

    def test_save_appends_managed_block_without_touching_user_content(self):
        original = "-- existing Lua source\n"
        values = {option: spec[3] for option, spec in controls.OPTIONS.items()}
        with patch.object(controls, "get_settings", return_value=values), patch.object(
            controls, "read_config", return_value=original
        ), patch.object(controls, "save_config", return_value=Path("backup.bak")) as save:
            result = controls.save_settings({"general.gaps_in": 9})
        self.assertEqual(result, "backup.bak")
        written = save.call_args.args[0]
        self.assertTrue(written.startswith(original))
        self.assertIn("gaps_in = 9", written)
        self.assertIn(controls.BEGIN_MARKER, written)
        self.assertIn(controls.END_MARKER, written)

    def test_save_replaces_only_the_existing_managed_block(self):
        original = (
            "hl.config({ general = { gaps_in = 2 } })\n"
            + controls.BEGIN_MARKER + "\nold block\n"
            + controls.END_MARKER + "\n"
            + "-- later Lua source\n"
        )
        values = {option: spec[3] for option, spec in controls.OPTIONS.items()}
        with patch.object(controls, "get_settings", return_value=values), patch.object(
            controls, "read_config", return_value=original
        ), patch.object(controls, "save_config", return_value=Path("backup.bak")) as save:
            controls.save_settings({"general.gaps_out": 24})
        written = save.call_args.args[0]
        self.assertTrue(written.startswith("hl.config({ general = { gaps_in = 2 } })\n"))
        self.assertTrue(written.endswith("-- later Lua source\n"))
        self.assertNotIn("old block", written)
        self.assertIn("gaps_out = 24", written)

    def test_input_device_inventory_normalizes_connected_devices(self):
        payload = {
            "keyboards": [{"name": "USB Keyboard", "main": True, "active_keymap": "English (US)"}],
            "mice": [{"name": "USB Mouse", "default": True}],
            "touch": [{"name": "Touchpad"}],
        }
        with patch.object(controls, "_hyprctl", return_value=json.dumps(payload)):
            devices = controls.list_input_devices()
        self.assertEqual([item["type"] for item in devices], ["Keyboard", "Mouse", "Touch device"])
        self.assertTrue(devices[0]["default"])
        self.assertEqual(devices[0]["active_keymap"], "English (US)")

    def test_refuses_malformed_or_duplicate_markers(self):
        malformed = controls.BEGIN_MARKER + "\npartial"
        values = {option: spec[3] for option, spec in controls.OPTIONS.items()}
        with patch.object(controls, "get_settings", return_value=values), patch.object(
            controls, "read_config", return_value=malformed
        ):
            with self.assertRaises(ModuleError):
                controls.save_settings({"general.gaps_in": 7})


if __name__ == "__main__":
    unittest.main()
