import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import startup_apps as apps
from module_manager import ModuleError


class StartupAppsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.user = root / "user" / "autostart"
        self.system = root / "system" / "autostart"

    def test_add_list_toggle_and_remove_user_entry(self):
        with patch.multiple(apps, USER_DIR=self.user, SYSTEM_DIRS=[self.system]):
            filename = apps.add_startup_app("My Terminal", 'kitty --class "work terminal"')
            rows = apps.list_startup_apps()
            self.assertEqual(rows[0]["filename"], filename)
            self.assertTrue(rows[0]["enabled"])
            self.assertEqual(rows[0]["exec"], 'kitty --class "work terminal"')
            apps.set_startup_enabled(filename, False)
            self.assertFalse(apps.list_startup_apps()[0]["enabled"])
            apps.set_startup_enabled(filename, True)
            self.assertTrue(apps.list_startup_apps()[0]["enabled"])
            apps.remove_startup_app(filename)
            self.assertEqual(apps.list_startup_apps(), [])

    def test_system_entry_can_be_disabled_and_reenabled_with_user_override(self):
        with patch.multiple(apps, USER_DIR=self.user, SYSTEM_DIRS=[self.system]):
            self.system.mkdir(parents=True)
            (self.system / "nm-applet.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Network Applet\nExec=nm-applet\n",
                encoding="utf-8",
            )
            apps.set_startup_enabled("nm-applet.desktop", False)
            self.assertFalse(apps.list_startup_apps()[0]["enabled"])
            self.assertEqual(apps.list_startup_apps()[0]["scope"], "user override")
            apps.set_startup_enabled("nm-applet.desktop", True)
            self.assertFalse((self.user / "nm-applet.desktop").exists())
            self.assertTrue(apps.list_startup_apps()[0]["enabled"])

    def test_respects_gnome_autostart_disabled_flag(self):
        with patch.multiple(apps, USER_DIR=self.user, SYSTEM_DIRS=[self.system]):
            self.system.mkdir(parents=True)
            (self.system / "disabled.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Disabled App\nExec=disabled-app\nX-GNOME-Autostart-enabled=false\n",
                encoding="utf-8",
            )
            rows = apps.list_startup_apps()
            self.assertFalse(rows[0]["enabled"])

    def test_rejects_invalid_commands_and_removing_system_entries(self):
        with patch.multiple(apps, USER_DIR=self.user, SYSTEM_DIRS=[self.system]):
            with self.assertRaises(ModuleError):
                apps.add_startup_app("Bad", "kitty %f")
            with self.assertRaises(ModuleError):
                apps.add_startup_app("Bad", "kitty 'unterminated")
            with self.assertRaises(ModuleError):
                apps.remove_startup_app("not-owned.desktop")


if __name__ == "__main__":
    unittest.main()
