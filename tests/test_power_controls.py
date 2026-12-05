from __future__ import annotations

import unittest
from unittest.mock import patch, Mock

import power_controls
from module_manager import ModuleError


class PowerControlsTests(unittest.TestCase):
    @patch("power_controls.subprocess.run")
    @patch("power_controls.shutil.which", return_value="/usr/bin/powerprofilesctl")
    def test_power_profile_get_and_set(self, _which, run):
        run.return_value = Mock(returncode=0, stdout="balanced\n", stderr="")
        self.assertEqual(power_controls.power_profile_status(), "balanced")
        power_controls.set_power_profile("power-saver")
        self.assertEqual(run.call_args.args[0], ["powerprofilesctl", "set", "power-saver"])

    @patch("power_controls.subprocess.run")
    @patch("power_controls.shutil.which", return_value="/usr/bin/systemctl")
    def test_idle_service_uses_user_manager(self, _which, run):
        run.return_value = Mock(returncode=0, stdout="", stderr="")
        power_controls.set_idle_service("enable")
        self.assertEqual(run.call_args.args[0], ["systemctl", "--user", "enable", "hypridle.service"])

    def test_power_profile_allowlist(self):
        with self.assertRaises(ModuleError):
            power_controls.set_power_profile("custom-command")

    def test_idle_action_allowlist(self):
        with self.assertRaises(ModuleError):
            power_controls.set_idle_service("restart-now")


if __name__ == "__main__":
    unittest.main()
