import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import visual_keybinds as manager
from module_manager import ModuleError


class VisualKeybindTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        manager.APP_CONFIG = root / "config"
        manager.STATE_FILE = manager.APP_CONFIG / "keybinds.json"
        manager.GENERATED_FILE = manager.APP_CONFIG / "keybinds.lua"
        manager.MAIN_CONFIG = root / "hyprland.lua"
        manager.MAIN_CONFIG.write_text("local hl = require('hyprland')\n", encoding="utf-8")
        self.hyprctl = patch.object(manager, "_run_hyprctl", return_value="")
        self.hyprctl.start()
        self.addCleanup(self.hyprctl.stop)
        self.which = patch.object(manager, "shutil_which", return_value="/usr/bin/hyprctl")
        self.which.start()
        self.addCleanup(self.which.stop)
        self.active = patch.object(manager, "_active_binds", return_value=[])
        self.active.start()
        self.addCleanup(self.active.stop)

    def item(self, **overrides):
        values = {
            "id": "open-terminal",
            "key": "SUPER + RETURN",
            "dispatcher": "exec",
            "args": "kitty",
            "description": "Open terminal",
        }
        values.update(overrides)
        return values


    def test_describe_exec_known_application(self):
        action, details = manager.describe_binding("exec", "kitty")
        self.assertEqual(action, "Launch Kitty terminal")
        self.assertIn("Command: kitty", details)

    def test_describe_workspace_and_direction_dispatchers(self):
        action, _ = manager.describe_binding("workspace", "3")
        self.assertEqual(action, "Switch to workspace 3")
        action, _ = manager.describe_binding("movefocus", "l")
        self.assertEqual(action, "Focus the window to the left")

    def test_explicit_description_is_preferred(self):
        action, details = manager.describe_binding("killactive", "", "Close my current app")
        self.assertEqual(action, "Close my current app")
        self.assertIn("killactive", details)

    def test_unknown_dispatcher_keeps_raw_information(self):
        action, details = manager.describe_binding("customaction", "some arguments")
        self.assertIn("customaction", action)
        self.assertIn("some arguments", details)

    def test_add_persists_and_generates_lua(self):
        manager.add_keybind(self.item())
        saved = json.loads(manager.STATE_FILE.read_text(encoding="utf-8"))
        self.assertEqual(saved[0]["id"], "open-terminal")
        generated = manager.GENERATED_FILE.read_text(encoding="utf-8")
        self.assertIn('key = "SUPER + RETURN"', generated)
        self.assertIn('command = "kitty"', generated)
        self.assertIn('description = "Open terminal"', generated)

    def test_active_lua_bind_registry_reference_is_not_used_as_command_args(self):
        payload = [{
            "key": "RETURN",
            "modmask": 64,
            "dispatcher": "__lua",
            "arg": "13",
            "submap": "",
            "description": "",
        }]
        self.active.stop()
        with patch.object(manager, "_run_hyprctl", return_value=json.dumps(payload)):
            bind = manager._active_binds()[0]
        self.assertEqual(bind["dispatcher"], "__lua")
        self.assertEqual(bind["args"], "")
        self.assertEqual(bind["lua_ref"], "13")

    def test_lua_callback_is_not_misrepresented_as_a_dispatcher_argument(self):
        action, details = manager.describe_binding("__lua", "13")
        self.assertIn("Lua callback", action)
        self.assertIn("Opaque Lua registry reference", details)

    def test_exec_command_is_written_as_a_direct_lua_command(self):
        generated = manager._render([manager._validate(self.item())])
        self.assertIn('command = "kitty"', generated)
        self.assertIn('hl.dsp.exec_cmd(item.command)', generated)
        self.assertIn('description = item.description', generated)

    def test_multimedia_key_name_case_is_preserved(self):
        self.assertEqual(
            manager._normalize_key("SUPER + XF86AudioRaiseVolume"),
            "SUPER + XF86AudioRaiseVolume",
        )

    def test_modifier_order_is_canonicalized(self):
        manager.add_keybind(self.item(key="SUPER + SHIFT + RETURN"))
        saved = json.loads(manager.STATE_FILE.read_text(encoding="utf-8"))
        self.assertEqual(saved[0]["key"], "SHIFT + SUPER + RETURN")

    def test_duplicate_id_and_key_are_rejected(self):
        manager.add_keybind(self.item())
        with self.assertRaises(ModuleError):
            manager.add_keybind(self.item(id="another-id"))
        with self.assertRaises(ModuleError):
            manager.add_keybind(self.item(key="SUPER + SPACE"))

    def test_active_conflict_is_rejected(self):
        self.active.stop()
        self.active = patch.object(manager, "_active_binds", return_value=[
            {"key": "SUPER + RETURN", "dispatcher": "exec", "args": "foot"}
        ])
        self.active.start()
        with self.assertRaises(ModuleError):
            manager.add_keybind(self.item())

    def test_replacing_active_shortcut_unbinds_original_key(self):
        self.active.stop()
        self.active = patch.object(manager, "_active_binds", return_value=[
            {"key": "SUPER + RETURN", "dispatcher": "exec", "args": "kitty", "submap": ""}
        ])
        self.active.start()
        self.addCleanup(self.active.stop)
        manager.add_keybind(
            self.item(
                id="new-terminal",
                key="SHIFT + SUPER + RETURN",
                replaces_key="SUPER + RETURN",
                args="foot",
            ),
            allow_conflict=True,
        )
        generated = manager.GENERATED_FILE.read_text(encoding="utf-8")
        self.assertIn('unbind = "SUPER + RETURN"', generated)
        self.assertIn('key = "SHIFT + SUPER + RETURN"', generated)

    def test_submap_shortcuts_cannot_be_overridden(self):
        self.active.stop()
        self.active = patch.object(manager, "_active_binds", return_value=[
            {"key": "SUPER + RETURN", "dispatcher": "exec", "args": "foot", "submap": "resize"}
        ])
        self.active.start()
        self.addCleanup(self.active.stop)
        with self.assertRaises(ModuleError):
            manager.add_keybind(self.item(), allow_conflict=True)

    def test_active_conflict_can_be_explicitly_overridden(self):
        self.active.stop()
        self.active = patch.object(manager, "_active_binds", return_value=[
            {"key": "SUPER + RETURN", "dispatcher": "exec", "args": "foot"}
        ])
        self.active.start()
        self.addCleanup(self.active.stop)
        manager.add_keybind(self.item(), allow_conflict=True)
        saved = json.loads(manager.STATE_FILE.read_text(encoding="utf-8"))
        self.assertEqual(saved[0]["key"], "SUPER + RETURN")

    def test_update_and_delete_managed_keybind(self):
        manager.add_keybind(self.item())
        manager.update_keybind("open-terminal", self.item(
            key="SUPER + SHIFT + RETURN", args="foot"
        ))
        saved = json.loads(manager.STATE_FILE.read_text(encoding="utf-8"))
        self.assertEqual(saved[0]["key"], "SHIFT + SUPER + RETURN")
        self.assertIn("foot", manager.GENERATED_FILE.read_text(encoding="utf-8"))
        manager.delete_keybind("open-terminal")
        self.assertEqual(json.loads(manager.STATE_FILE.read_text(encoding="utf-8")), [])

    def test_list_marks_active_and_managed_entries(self):
        manager.add_keybind(self.item())
        self.active.stop()
        self.active = patch.object(manager, "_active_binds", return_value=[
            {"id": "active-0", "key": "SUPER + RETURN", "dispatcher": "exec",
             "args": "kitty", "description": "", "source": "Hyprland", "managed": False}
        ])
        self.active.start()
        rows = manager.list_keybinds()
        self.assertEqual(len(rows), 2)
        self.assertFalse(rows[0]["managed"])
        self.assertTrue(rows[0]["conflict"])
        self.assertTrue(rows[1]["managed"])

    def test_shortcuts_created_before_enable_are_installed_later(self):
        manager.add_keybind(self.item())
        manager.install()
        self.assertIn(manager.BEGIN_MARKER, manager.MAIN_CONFIG.read_text(encoding="utf-8"))
        self.assertIn("SUPER + RETURN", manager.GENERATED_FILE.read_text(encoding="utf-8"))

    def test_install_rejects_new_submap_collisions(self):
        manager._save_managed([manager._validate(self.item())])
        self.active.stop()
        self.active = patch.object(manager, "_active_binds", return_value=[
            {"key": "SUPER + RETURN", "dispatcher": "exec", "args": "foot", "submap": "resize"}
        ])
        self.active.start()
        self.addCleanup(self.active.stop)
        with self.assertRaises(ModuleError):
            manager.install()
        self.assertFalse(manager.GENERATED_FILE.exists())
        self.assertNotIn(manager.BEGIN_MARKER, manager.MAIN_CONFIG.read_text(encoding="utf-8"))

    def test_install_and_uninstall_only_touch_marked_import(self):
        manager.MAIN_CONFIG.chmod(0o640)
        manager.install()
        self.assertEqual(manager.MAIN_CONFIG.stat().st_mode & 0o777, 0o640)
        content = manager.MAIN_CONFIG.read_text(encoding="utf-8")
        self.assertIn(manager.BEGIN_MARKER, content)
        self.assertIn(str(manager.GENERATED_FILE), content)
        manager.uninstall()
        self.assertEqual(manager.MAIN_CONFIG.stat().st_mode & 0o777, 0o640)
        content = manager.MAIN_CONFIG.read_text(encoding="utf-8")
        self.assertNotIn(manager.BEGIN_MARKER, content)
        self.assertIn("local hl = require", content)

    def test_reload_failure_rolls_back_managed_state(self):
        manager.add_keybind(self.item())
        self._run_marker()
        self.hyprctl.stop()
        self.hyprctl = patch.object(
            manager, "_run_hyprctl",
            side_effect=ModuleError("reload failed"),
        )
        self.hyprctl.start()
        self.addCleanup(self.hyprctl.stop)
        with self.assertRaises(ModuleError):
            manager.update_keybind("open-terminal", self.item(args="foot"))
        saved = json.loads(manager.STATE_FILE.read_text(encoding="utf-8"))
        self.assertEqual(saved[0]["args"], "kitty")

    def _run_marker(self):
        content = manager.MAIN_CONFIG.read_text(encoding="utf-8")
        manager.MAIN_CONFIG.write_text(
            content + manager.BEGIN_MARKER + "\n" + manager.END_MARKER + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    unittest.main()
