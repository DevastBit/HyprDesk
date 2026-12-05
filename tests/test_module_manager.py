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
            '[[settings]]\nkey = "enabled_option"\ntype = "boolean"\ndefault = true\n'
            '[[settings]]\nkey = "timeout"\ntype = "integer"\ndefault = 100\nmin = 10\nmax = 200\n'
            '[[settings]]\nkey = "layout"\ntype = "choice"\ndefault = "compact"\nchoices = ["compact", "wide"]\n',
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

    def test_refresh_reapplies_an_enabled_module(self):
        self.manager.enable("sample")
        enable_script = self.module_dir / "enable.sh"
        enable_script.write_text(
            '#!/usr/bin/env bash\ntouch "$XDG_STATE_HOME/sample/refreshed"\n',
            encoding="utf-8",
        )
        self.manager.refresh("sample")
        self.assertTrue((self.xdg_state / "sample" / "refreshed").is_file())

    def test_unknown_module_fails_safely(self):
        with self.assertRaises(ModuleError):
            self.manager.enable("missing")

    def test_creates_global_and_module_settings_paths(self):
        global_path = self.manager.configure()
        module_path = self.manager.configure("sample")
        self.assertEqual(global_path, config_dir() / "settings.toml")
        self.assertTrue(global_path.is_file())
        self.assertTrue(module_path.is_file())

    def test_active_module_settings_apply_and_roll_back_on_failure(self):
        self.manager.enable("sample")
        self.manager.update_module_settings("sample", {
            "enabled_option": False,
            "timeout": 125,
            "layout": "wide",
        })
        self.assertEqual(self.manager.load_module_settings("sample")["timeout"], 125)

        enable_script = self.module_dir / "enable.sh"
        enable_script.write_text("#!/usr/bin/env bash\nexit 7\n", encoding="utf-8")
        with self.assertRaises(ModuleError):
            self.manager.update_module_settings("sample", {
                "enabled_option": True,
                "timeout": 175,
                "layout": "compact",
            })
        self.assertEqual(self.manager.load_module_settings("sample")["timeout"], 125)

    def test_global_settings_round_trip(self):
        settings = load_global_settings()
        settings["appearance"]["theme"] = "dark"
        settings["appearance"]["compact_mode"] = True
        save_global_settings(settings)
        loaded = load_global_settings()
        self.assertEqual(loaded["appearance"]["theme"], "dark")
        self.assertTrue(loaded["appearance"]["compact_mode"])

    def test_global_settings_cannot_disable_floating_window_policy(self):
        legacy_path = config_dir() / "settings.toml"
        legacy_path.parent.mkdir(parents=True, exist_ok=True)
        legacy_path.write_text(
            '[window]\n'
            'startup_mode = "tiled"\n',
            encoding="utf-8",
        )
        self.assertEqual(load_global_settings()["window"]["startup_mode"], "floating")

        settings = load_global_settings()
        settings["window"]["startup_mode"] = "tiled"
        save_global_settings(settings)
        self.assertEqual(load_global_settings()["window"]["startup_mode"], "floating")

    def test_module_settings_round_trip_and_schema_validation(self):
        self.manager.save_module_settings("sample", {
            "enabled_option": False,
            "timeout": 150,
            "layout": "wide",
        })
        loaded = self.manager.load_module_settings("sample")
        self.assertFalse(loaded["enabled_option"])
        self.assertEqual(loaded["timeout"], 150)
        self.assertEqual(loaded["layout"], "wide")
        payload = self.manager.module_settings_payload("sample")
        self.assertEqual(payload["id"], "sample")
        self.assertEqual(
            {item["key"]: item["value"] for item in payload["settings"]},
            loaded,
        )
        with self.assertRaises(ModuleError):
            self.manager.save_module_settings("sample", {"enabled_option": "false"})
        with self.assertRaises(ModuleError):
            self.manager.save_module_settings("sample", {"timeout": 500})


if __name__ == "__main__":
    unittest.main()
