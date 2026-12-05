from __future__ import annotations

import unittest
from unittest.mock import patch, Mock

import system_io
from module_manager import ModuleError


class SystemIOTests(unittest.TestCase):
    @patch("system_io.subprocess.run")
    @patch("system_io.shutil.which", return_value="/usr/bin/wpctl")
    def test_audio_status_parses_volume_and_mute(self, _which, run):
        run.return_value = Mock(returncode=0, stdout="Volume: 0.72 [MUTED]\n", stderr="")
        self.assertEqual(system_io.audio_status(), {"volume": 72, "muted": True})

    @patch("system_io.subprocess.run")
    @patch("system_io.shutil.which", return_value="/usr/bin/wpctl")
    def test_volume_is_bounded_and_uses_numeric_value(self, _which, run):
        system_io.set_audio_volume(85)
        self.assertEqual(run.call_args.args[0], ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "0.85"])
        with self.assertRaises(ModuleError):
            system_io.set_audio_volume(151)

    @patch("system_io.subprocess.run")
    @patch("system_io.shutil.which", return_value="/usr/bin/nmcli")
    def test_wifi_toggle_uses_fixed_command(self, _which, run):
        run.return_value = Mock(returncode=0, stdout="", stderr="")
        system_io.set_wifi_enabled(False)
        self.assertEqual(run.call_args.args[0], ["nmcli", "radio", "wifi", "off"])

    @patch("system_io.subprocess.run")
    @patch("system_io.shutil.which", return_value="/usr/bin/bluetoothctl")
    def test_bluetooth_power_uses_fixed_command(self, _which, run):
        run.return_value = Mock(returncode=0, stdout="", stderr="")
        system_io.set_bluetooth_enabled(True)
        self.assertEqual(run.call_args.args[0], ["bluetoothctl", "power", "on"])

    @patch("system_io.shutil.which", return_value=None)
    def test_missing_optional_tool_is_reported(self, _which):
        with self.assertRaisesRegex(ModuleError, "not installed"):
            system_io.audio_status()


if __name__ == "__main__":
    unittest.main()
