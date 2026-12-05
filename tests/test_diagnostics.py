import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import diagnostics


class DiagnosticsTests(unittest.TestCase):
    def test_report_contains_version_errors_and_live_inventory(self):
        with patch.object(diagnostics, "_hyprctl", side_effect=["Hyprland 0.57.2", ""]), patch.object(
            diagnostics, "list_monitors", return_value=[{
                "name": "DP-1", "width": 2560, "height": 1440,
                "refresh_rate": 144.0, "scale": 1.0, "x": 0, "y": 0,
            }]
        ), patch.object(diagnostics, "list_windows", return_value=[{
            "title": "Terminal", "class": "foot", "workspace_name": "2", "monitor": "DP-1",
        }]), patch.object(diagnostics, "list_workspaces", return_value=[{
            "name": "2: Web", "monitor": "DP-1", "windows": 1,
        }]):
            report = diagnostics.collect_diagnostics()
        self.assertIn("Hyprland 0.57.2", report)
        self.assertIn("DP-1: 2560x1440 @ 144.00 Hz", report)
        self.assertIn("Terminal [foot]", report)
        self.assertIn("2: Web", report)

    def test_report_keeps_going_when_a_probe_fails(self):
        from module_manager import ModuleError
        with patch.object(diagnostics, "_hyprctl", side_effect=ModuleError("not connected")), patch.object(
            diagnostics, "list_monitors", side_effect=ModuleError("monitor query failed")
        ), patch.object(diagnostics, "list_windows", return_value=[]), patch.object(
            diagnostics, "list_workspaces", return_value=[]
        ):
            report = diagnostics.collect_diagnostics()
        self.assertIn("Unavailable: not connected", report)
        self.assertIn("Unavailable: monitor query failed", report)
        self.assertIn("None reported.", report)


if __name__ == "__main__":
    unittest.main()
