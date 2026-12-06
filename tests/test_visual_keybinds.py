import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import visual_keybinds as manager
from lua_keybind_parser import scan_lua_keybinds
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
        self.assertIn('hl.bind("SUPER + RETURN"', generated)
        self.assertIn('hl.dsp.exec_cmd("kitty")', generated)
        self.assertIn('description = "Open terminal"', generated)

    def test_lua_callback_is_not_misrepresented_as_a_dispatcher_argument(self):
        action, details = manager.describe_binding("__lua", "13")
        self.assertIn("Lua callback", action)
        self.assertIn("Opaque Lua registry reference", details)

    def test_exec_command_is_written_as_a_direct_lua_command(self):
        generated = manager._render([manager._validate(self.item())])
        self.assertIn('hl.dsp.exec_cmd("kitty")', generated)
        self.assertIn('hl.dsp.exec_cmd("kitty")', generated)
        self.assertIn('description = "Open terminal"', generated)

    def test_lua_source_index_resolves_mod_variable_and_dispatcher(self):
        config = Path(self.temp.name) / "hypr"
        config.mkdir()
        (config / "keys.lua").write_text(
            'local mainMod = "SUPER"\n'
            'local terminal = "kitty"\n'
            'hl.bind(mainMod .. " + RETURN", hl.dsp.exec_cmd(terminal))\n'
            'hl.bind("SUPER + V", hl.dsp.window.float({ action = "toggle" }), { repeating = true, description = "Toggle float" })\n',
            encoding="utf-8",
        )
        indexed = scan_lua_keybinds(config)
        terminal = indexed["super + return"][0]
        self.assertEqual(terminal["dispatcher"], "exec_cmd")
        self.assertEqual(terminal["args"], "kitty")
        floating = indexed["super + v"][0]
        self.assertEqual(floating["dispatcher"], "window.float")
        self.assertTrue(floating["flags"]["repeating"])
        self.assertEqual(floating["source_description"], "Toggle float")
        (config / "shared.lua").write_text('MainMod = "ALT"\n', encoding="utf-8")
        (config / "extra.lua").write_text(
            'hl.bind(MainMod .. " + T", hl.dsp.exec_cmd("foot"))\n',
            encoding="utf-8",
        )
        indexed = scan_lua_keybinds(config)
        self.assertEqual(indexed["alt + t"][0]["args"], "foot")

    def test_active_bind_rows_attach_parsed_lua_source_metadata(self):
        self.active.stop()
        self.hyprctl.stop()
        self.hyprctl = patch.object(
            manager,
            "_run_hyprctl",
            return_value=json.dumps([{
                "key": "RETURN",
                "modmask": 64,
                "dispatcher": "HL.Dispatcher(exec_cmd)",
                "arg": "13",
                "submap": "",
                "description": "",
            }]),
        )
        self.hyprctl.start()
        self.addCleanup(self.hyprctl.stop)
        source_item = {
            "dispatcher": "exec_cmd",
            "args": "kitty",
            "lua_expression": 'hl.dsp.exec_cmd("kitty")',
            "action_kind": "command",
            "source_expression": 'hl.dsp.exec_cmd("kitty")',
            "source_resolved": True,
            "flags": {"locked": True},
            "source_file": "/tmp/hypr/keys.lua",
            "source_line": 12,
            "source_description": "Open terminal",
            "submap_resets": {},
        }
        with patch.object(manager, "scan_lua_keybinds", side_effect=[
            {}, {"super + return": [source_item]}
        ]):
            bind = manager._active_binds()[0]
        self.assertEqual(bind["dispatcher"], "exec_cmd")
        self.assertEqual(bind["args"], "kitty")
        self.assertEqual(bind["source_file"], "/tmp/hypr/keys.lua")
        self.assertTrue(bind["flags"]["locked"])
        self.assertEqual(bind["description"], "Open terminal")

    def test_lua_parser_preserves_submap_reset_target(self):
        config = Path(self.temp.name) / "hypr"
        config.mkdir()
        (config / "submaps.lua").write_text(
            'hl.define_submap("resize", "reset", function()\n'
            '    hl.bind("LEFT", hl.dsp.window.resize({ x = -10, y = 0 }), { repeating = true })\n'
            'end)\n',
            encoding="utf-8",
        )
        indexed = scan_lua_keybinds(config)
        bind = indexed["left"][0]
        self.assertEqual(bind["submap_resets"]["resize"], "reset")

    def test_submap_override_migrates_literal_binds_without_dropping_neighbors(self):
        self.active.stop()
        self.active = patch.object(manager, "_active_binds", return_value=[
            {
                "key": "LEFT", "dispatcher": "window.resize",
                "args": '{ x = -10, y = 0 }', "description": "",
                "submap": "resize", "submap_reset": "reset",
                "flags": {"repeating": True}, "source_resolved": True,
                "action_kind": "dispatcher",
                "lua_expression": "hl.dsp.window.resize({ x = -10, y = 0 })",
                "managed_by_hyprdesk": False,
            },
            {
                "key": "RIGHT", "dispatcher": "window.resize",
                "args": '{ x = 10, y = 0 }', "description": "",
                "submap": "resize", "submap_reset": "reset",
                "flags": {"repeating": True}, "source_resolved": True,
                "action_kind": "dispatcher",
                "lua_expression": "hl.dsp.window.resize({ x = 10, y = 0 })",
                "managed_by_hyprdesk": False,
            },
        ])
        self.active.start()
        manager.add_keybind(self.item(
            id="close-left",
            key="LEFT",
            dispatcher="window.close",
            args="",
            replaces_key="LEFT",
            submap="resize",
            submap_reset="reset",
        ), allow_conflict=True)
        generated = manager.GENERATED_FILE.read_text(encoding="utf-8")
        self.assertIn('hl.define_submap("resize", "reset", function()', generated)
        self.assertIn('hl.bind("RIGHT", hl.dsp.window.resize({ x = 10, y = 0 })', generated)
        self.assertIn('hl.bind("LEFT", hl.dsp.window.close()', generated)
        records = json.loads(manager.STATE_FILE.read_text(encoding="utf-8"))
        left_override = next(entry for entry in records if entry["key"] == "LEFT")
        self.assertTrue(left_override["source_backup"])
        self.assertTrue(manager.delete_keybind(left_override["id"]))
        restored = manager.GENERATED_FILE.read_text(encoding="utf-8")
        self.assertIn('hl.bind("LEFT", hl.dsp.window.resize({ x = -10, y = 0 })', restored)
        self.assertNotIn('hl.dsp.window.close()', restored)
        manager.install()
        self.assertIn(manager.BEGIN_MARKER, manager.MAIN_CONFIG.read_text(encoding="utf-8"))

    def test_generated_bind_preserves_flags_submap_and_lua_dispatcher(self):
        item = manager._validate(self.item(
            dispatcher="window.float",
            args='{ action = "toggle" }',
            submap="resize",
            flags={"repeating": True, "locked": True},
        ))
        generated = manager._render([item])
        self.assertIn('hl.define_submap("resize"', generated)
        self.assertIn('hl.dsp.window.float({ action = "toggle" })', generated)
        self.assertIn('repeating = true', generated)
        self.assertIn('locked = true', generated)

    def test_device_filter_flag_is_parsed_and_rendered(self):
        config = Path(self.temp.name) / "hypr"
        config.mkdir()
        (config / "device.lua").write_text(
            'hl.bind("SUPER + K", hl.dsp.exec_cmd("kitty"), { device = { inclusive = true, list = { "kbd-one", "kbd-two" } }, allow_input_capture = true })\n',
            encoding="utf-8",
        )
        parsed = scan_lua_keybinds(config)["super + k"][0]
        self.assertEqual(parsed["flags"]["device"]["list"], ["kbd-one", "kbd-two"])
        self.assertTrue(parsed["flags"]["allow_input_capture"])
        item = manager._validate(self.item(flags={
            "device": {"inclusive": True, "list": ["kbd-one", "kbd-two"]},
            "allow_input_capture": True,
        }))
        generated = manager._render([item])
        self.assertIn('device = { inclusive = true, list = { "kbd-one", "kbd-two" } }', generated)
        self.assertIn("allow_input_capture = true", generated)

    def test_custom_lua_expression_is_preserved(self):
        item = manager._validate(self.item(
            dispatcher="custom",
            lua_expression='function() hl.dispatch(hl.dsp.window.close()) end',
        ))
        generated = manager._render([item])
        self.assertIn('function() hl.dispatch(hl.dsp.window.close()) end', generated)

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
        self.assertIn('hl.unbind("SUPER + RETURN")', generated)
        self.assertIn('hl.bind("SHIFT + SUPER + RETURN"', generated)

    def test_global_shortcut_can_share_a_key_with_a_submap(self):
        self.active.stop()
        self.active = patch.object(manager, "_active_binds", return_value=[
            {"key": "SUPER + RETURN", "dispatcher": "exec", "args": "foot", "submap": "resize"}
        ])
        self.active.start()
        self.addCleanup(self.active.stop)
        manager.add_keybind(self.item(), allow_conflict=True)
        saved = json.loads(manager.STATE_FILE.read_text(encoding="utf-8"))
        self.assertEqual(saved[0]["key"], "SUPER + RETURN")
        self.assertEqual(saved[0]["submap"], "")

    def test_multiple_actions_on_one_key_are_not_silently_discarded(self):
        self.active.stop()
        self.active = patch.object(manager, "_active_binds", return_value=[
            {"key": "SUPER + RETURN", "dispatcher": "exec_cmd", "args": "kitty", "submap": ""},
            {"key": "SUPER + RETURN", "dispatcher": "window.float", "args": "", "submap": ""},
        ])
        self.active.start()
        self.addCleanup(self.active.stop)
        with self.assertRaisesRegex(ModuleError, "multiple source actions"):
            manager.add_keybind(self.item(replaces_key="SUPER + RETURN"), allow_conflict=True)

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

    def test_install_allows_same_key_in_a_different_submap(self):
        manager._save_managed([manager._validate(self.item())])
        self.active.stop()
        self.active = patch.object(manager, "_active_binds", return_value=[
            {"key": "SUPER + RETURN", "dispatcher": "exec_cmd", "args": "foot", "submap": "resize"}
        ])
        self.active.start()
        self.addCleanup(self.active.stop)
        manager.install()
        self.assertIn(manager.BEGIN_MARKER, manager.MAIN_CONFIG.read_text(encoding="utf-8"))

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
