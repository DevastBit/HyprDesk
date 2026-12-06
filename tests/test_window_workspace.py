import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import window_workspace as manager
from module_manager import ModuleError


class WindowWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"HYPRLAND_INSTANCE_SIGNATURE": "test"})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_window_inventory_normalizes_hyprctl_fields(self):
        payload = [{
            "address": "0xabc", "title": "Terminal", "class": "foot",
            "workspace": {"id": 2, "name": "2"}, "monitor": 0,
            "floating": True, "fullscreen": 1, "pinned": False,
            "focusHistoryID": 0,
        }]
        with patch.object(manager, "_json_array", return_value=payload):
            rows = manager.list_windows()
        self.assertEqual(rows[0]["address"], "0xabc")
        self.assertEqual(rows[0]["workspace_name"], "2")
        self.assertTrue(rows[0]["floating"])
        self.assertTrue(rows[0]["fullscreen"])

    def test_workspace_inventory(self):
        with patch.object(manager, "_json_array", return_value=[{
            "id": 3, "name": "3: Web", "monitor": "DP-1", "windows": 2,
            "lastwindowtitle": "Browser",
        }]):
            rows = manager.list_workspaces()
        self.assertEqual(rows[0]["name"], "3: Web")
        self.assertEqual(rows[0]["windows"], 2)

    def test_monitor_inventory_normalizes_display_metadata(self):
        payload = [{
            "name": "DP-1", "description": "External display",
            "make": "Dell", "model": "U2723QE", "width": 3840,
            "height": 2160, "refreshRate": 59.997, "scale": 1.25,
            "x": 0, "y": 0, "focused": True,
            "availableModes": ["3840x2160@60.00Hz", "2560x1440@60.00Hz"],
        }]
        with patch.object(manager, "_json_array", return_value=payload):
            rows = manager.list_monitors()
        self.assertEqual(rows[0]["name"], "DP-1")
        self.assertEqual(rows[0]["width"], 3840)
        self.assertEqual(rows[0]["height"], 2160)
        self.assertEqual(rows[0]["make"], "Dell")
        self.assertTrue(rows[0]["focused"])
        self.assertEqual(len(rows[0]["available_modes"]), 2)

    def test_focus_monitor_validates_name(self):
        with patch.object(manager, "_hyprctl") as run:
            manager.focus_monitor("DP-1")
        run.assert_called_once_with("dispatch", "focusmonitor", "DP-1")
        with self.assertRaises(ModuleError):
            manager.focus_monitor("DP-1;exit")

    def test_dispatch_uses_validated_window_address(self):
        with patch.object(manager, "_hyprctl") as run:
            manager.focus_window("0x123abc")
        run.assert_called_once_with("dispatch", "focuswindow", "address:0x123abc")

    def test_invalid_window_address_is_rejected(self):
        with self.assertRaises(ModuleError):
            manager.close_window("0x123;exit")

    def test_move_window_uses_silent_workspace_dispatch(self):
        with patch.object(manager, "_hyprctl") as run:
            manager.move_window("0xabcd", "name:Web")
        run.assert_called_once_with(
            "dispatch", "movetoworkspacesilent", "name:Web,address:0xabcd"
        )

    def test_invalid_workspace_selector_is_rejected(self):
        with self.assertRaises(ModuleError):
            manager.focus_workspace("1; exit")

    def test_minimize_and_restore_preserve_original_workspace(self):
        with tempfile.TemporaryDirectory() as state_home:
            with patch.dict(os.environ, {"XDG_STATE_HOME": state_home}):
                payload = [{
                    "address": "0xabc", "title": "Terminal", "class": "foot",
                    "workspace": {"id": 3, "name": "3"}, "monitor": 0,
                    "floating": False, "fullscreen": 0, "pinned": False,
                }]
                with patch.object(manager, "_json_array", return_value=payload), patch.object(
                    manager, "_hyprctl"
                ) as run:
                    manager.minimize_window("0xabc")
                    state_file = Path(state_home) / "hyprdesk" / "minimized-windows.json"
                    saved = json.loads(state_file.read_text(encoding="utf-8"))
                    self.assertEqual(saved["0xabc"]["workspace_name"], "3")
                    run.assert_called_with(
                        "dispatch", "movetoworkspacesilent",
                        "special:hyprdesk-minimized,address:0xabc",
                    )
                    manager.restore_window("0xabc")
                    self.assertEqual(json.loads(state_file.read_text(encoding="utf-8")), {})
                    run.assert_called_with(
                        "dispatch", "movetoworkspacesilent", "3,address:0xabc"
                    )

    def test_layout_switching_is_limited_to_supported_layouts(self):
        with patch.object(manager, "_hyprctl") as run:
            manager.set_layout("master")
        run.assert_called_once_with("keyword", "general:layout", "master")
        with self.assertRaises(ModuleError):
            manager.set_layout("unknown")

    def test_split_ratio_adjustment_is_bounded(self):
        with patch.object(manager, "_hyprctl") as run:
            manager.adjust_split_ratio(0.05)
        run.assert_called_once_with("dispatch", "splitratio", "+0.05")
        with self.assertRaises(ModuleError):
            manager.adjust_split_ratio(2.0)

    def test_minimize_rejects_unknown_window(self):
        with patch.object(manager, "_json_array", return_value=[]):
            with self.assertRaises(ModuleError):
                manager.minimize_window("0xabc")

    def test_workspace_create_and_rename(self):
        with patch.object(manager, "_hyprctl") as run:
            manager.create_workspace("Web")
            manager.rename_workspace(4, "Code")
        self.assertEqual(run.call_args_list[0].args, ("dispatch", "workspace", "name:Web"))
        self.assertEqual(run.call_args_list[1].args, ("dispatch", "renameworkspace", "4 Code"))


if __name__ == "__main__":
    unittest.main()
