import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
from module_manager import (  # noqa: E402
    ModuleManager,
    ModuleError,
    config_dir,
    load_global_settings,
    save_global_settings,
    state_path,
)


class ModuleManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "repo"
        self.module_dir = self.root / "modules" / "sample"
        self.module_dir.mkdir(parents=True)
        self.xdg_config = self.base / "config"
        self.xdg_state = self.base / "state"
        self.env = patch.dict(os.environ, {
            "XDG_CONFIG_HOME": str(self.xdg_config),
            "XDG_STATE_HOME": str(self.xdg_state),
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        (self.module_dir / "enable.sh").write_text(
            '#!/usr/bin/env bash\nmkdir -p "$XDG_STATE_HOME/sample"\ntouch "$XDG_STATE_HOME/sample/enabled"\n',
            encoding="utf-8",
        )
        (self.module_dir / "disable.sh").write_text(
            '#!/usr/bin/env bash\nrm -f "$XDG_STATE_HOME/sample/enabled"\n',
            encoding="utf-8",
        )
        (self.module_dir / "module.toml").write_text(
            'id = "sample"\nname = "Sample Module"\n'
            'enabled_marker = "{state}/sample/enabled"\n'
            'enable = ["bash", "{module_dir}/enable.sh"]\n'
            'disable = ["bash", "{module_dir}/disable.sh"]\n'
            '[[settings]]\nkey = "enabled_option"\ntype = "boolean"\ndefault = true\n',
            encoding="utf-8",
        )
        self.manager = ModuleManager(self.root)

    def test_discovers_module_manifest(self):
        modules = self.manager.discover()
        self.assertIn("sample", modules)
        self.assertEqual(modules["sample"]["name"], "Sample Module")

    def test_enable_and_disable_are_reflected_in_status(self):
        self.assertFalse(self.manager.status()["sample"]["enabled"])
        self.manager.enable("sample")
        self.assertTrue(self.manager.status()["sample"]["enabled"])
        saved = json.loads(state_path().read_text(encoding="utf-8"))
        self.assertTrue(saved["sample"]["enabled"])
        self.manager.disable("sample")
        self.assertFalse(self.manager.status()["sample"]["enabled"])

    def test_detects_module_installed_outside_manager(self):
        marker = self.xdg_state / "sample" / "enabled"
        marker.parent.mkdir(parents=True)
        marker.touch()
        self.assertTrue(self.manager.status()["sample"]["enabled"])

    def test_unknown_module_fails_safely(self):
        with self.assertRaises(ModuleError):
            self.manager.enable("missing")

    def test_creates_global_and_module_settings_paths(self):
        global_path = self.manager.configure()
        module_path = self.manager.configure("sample")
        self.assertEqual(global_path, config_dir() / "settings.toml")
        self.assertTrue(global_path.is_file())
        self.assertTrue(module_path.is_file())

    def test_global_settings_round_trip(self):
        settings = load_global_settings()
        settings["appearance"]["theme"] = "dark"
        settings["appearance"]["compact_mode"] = True
        save_global_settings(settings)
        loaded = load_global_settings()
        self.assertEqual(loaded["appearance"]["theme"], "dark")
        self.assertTrue(loaded["appearance"]["compact_mode"])

    def test_module_settings_round_trip_and_schema_validation(self):
        self.manager.save_module_settings("sample", {"enabled_option": False})
        self.assertFalse(self.manager.load_module_settings("sample")["enabled_option"])
        with self.assertRaises(ModuleError):
            self.manager.save_module_settings("sample", {"enabled_option": "false"})


if __name__ == "__main__":
    unittest.main()
