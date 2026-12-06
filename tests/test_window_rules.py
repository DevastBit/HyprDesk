import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import window_rules as rules
from module_manager import ModuleError


class WindowRulesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.config_path = Path(self.temp.name) / "hyprland.lua"
        self.config_path.write_text("-- user config\n", encoding="utf-8")
        self.config_patch = patch.object(rules, "read_config", side_effect=lambda: self.config_path.read_text())
        self.config_patch.start()
        self.addCleanup(self.config_patch.stop)
        self.save_patch = patch.object(rules, "save_config", side_effect=self._save)
        self.save_patch.start()
        self.addCleanup(self.save_patch.stop)

    def _save(self, content):
        self.config_path.write_text(content, encoding="utf-8")
        return Path("hyprland.lua.test.bak")

    def test_add_list_update_and_delete_managed_rule(self):
        first = {
            "name": "browser-float", "match_field": "class",
            "match_value": "^firefox$", "effect": "float", "value": True,
        }
        rules.save_rule(first)
        saved = rules.list_rules()
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["match_value"], "^firefox$")
        self.assertIn('hl.window_rule({ name = "hyprdesk-', self.config_path.read_text())

        saved[0]["effect"] = "workspace"
        saved[0]["value"] = "3"
        rules.save_rule(saved[0])
        self.assertEqual(rules.list_rules()[0]["effect"], "workspace")
        rules.delete_rule(saved[0]["id"])
        self.assertEqual(rules.list_rules(), [])
        self.assertIn(rules.END, self.config_path.read_text())

    def test_rejects_invalid_fields_and_unsafe_values(self):
        invalid = [
            {"name": "bad name", "match_field": "class", "match_value": "kitty", "effect": "float", "value": True},
            {"name": "bad", "match_field": "unknown", "match_value": "kitty", "effect": "float", "value": True},
            {"name": "bad", "match_field": "class", "match_value": "(", "effect": "float", "value": True},
            {"name": "bad", "match_field": "class", "match_value": "kitty", "effect": "size", "value": "800x600"},
            {"name": "bad", "match_field": "class", "match_value": "kitty", "effect": "opacity", "value": 2},
            {"name": "bad", "match_field": "class", "match_value": "kitty", "effect": "unknown", "value": True},
        ]
        invalid.append({"name": "lookahead", "match_field": "class", "match_value": "(?=kitty)", "effect": "float", "value": True})
        for item in invalid:
            with self.subTest(item=item), self.assertRaises(ModuleError):
                rules.save_rule(item)

    def test_rule_names_must_be_unique(self):
        rules.save_rule({"name": "browser", "match_field": "class", "match_value": "firefox", "effect": "float", "value": True})
        with self.assertRaises(ModuleError):
            rules.save_rule({"name": "browser", "match_field": "class", "match_value": "chromium", "effect": "float", "value": True})

    def test_refuses_damaged_or_duplicate_managed_markers(self):
        self.config_path.write_text(rules.BEGIN + "\n" + rules.END + "\n" + rules.END + "\n")
        with self.assertRaises(ModuleError):
            rules.list_rules()

    def test_rule_strings_are_escaped_in_lua(self):
        rules.save_rule({
            "name": "title-rule", "match_field": "title",
            "match_value": 'Editor "Preview"', "effect": "no_blur", "value": True,
        })
        self.assertIn(r'Editor \"Preview\"', self.config_path.read_text())


if __name__ == "__main__":
    unittest.main()
