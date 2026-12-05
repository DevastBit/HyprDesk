import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import hyprland_config as config
from module_manager import ModuleError


class HyprlandConfigTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.config_path = root / "config" / "hypr" / "hyprland.conf"
        self.backup_dir = root / "state" / "hyprdesk" / "hyprland-backups"
        self.config_path.parent.mkdir(parents=True)
        self.config_path.write_text("general { gaps_in = 5 }\n", encoding="utf-8")
        self.env = patch.multiple(
            config,
            CONFIG_PATH=self.config_path,
            BACKUP_DIR=self.backup_dir,
        )
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_save_creates_backup_and_reloads(self):
        with patch.object(config, "reload_config") as reload, patch.object(
            config, "config_errors", return_value="Config has no errors."
        ):
            backup = config.save_config("general { gaps_in = 9 }\n")
        self.assertEqual(self.config_path.read_text(), "general { gaps_in = 9 }\n")
        self.assertEqual(backup.read_text(), "general { gaps_in = 5 }\n")
        reload.assert_called_once()

    def test_save_rolls_back_when_validation_fails(self):
        with patch.object(config, "reload_config") as reload, patch.object(
            config, "config_errors", return_value="Config error in line 1"
        ):
            with self.assertRaises(ModuleError):
                config.save_config("invalid {")
        self.assertEqual(self.config_path.read_text(), "general { gaps_in = 5 }\n")
        self.assertEqual(reload.call_count, 2)

    def test_restore_backup_keeps_a_safety_copy(self):
        with patch.object(config, "reload_config"), patch.object(
            config, "config_errors", return_value=""
        ):
            backup = config.save_config("general { gaps_in = 8 }\n")
            config.save_config("general { gaps_in = 12 }\n")
            safety = config.restore_backup(str(backup))
        self.assertEqual(self.config_path.read_text(), "general { gaps_in = 8 }\n")
        self.assertTrue(safety.is_file())
        self.assertEqual(safety.read_text(), "general { gaps_in = 12 }\n")

    def test_rejects_empty_config_and_untrusted_backup_path(self):
        with self.assertRaises(ModuleError):
            config.save_config("  ")
        with self.assertRaises(ModuleError):
            config.restore_backup("/tmp/not-a-backup.bak")


if __name__ == "__main__":
    unittest.main()
