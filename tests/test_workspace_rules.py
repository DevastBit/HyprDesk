import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import workspace_rules as rules
from module_manager import ModuleError


class WorkspaceRulesTests(unittest.TestCase):
    def test_validate_and_render_multiple_fields(self):
        rule = rules._validate({
            "name": "coding", "workspace": "name:coding",
            "values": {"monitor": "DP-1", "default": True, "gaps_in": "4 6", "layout": "master"},
        })
        rendered = rules._render([rule])
        self.assertIn('hl.workspace_rule({ workspace = "name:coding"', rendered)
        self.assertIn('monitor = "DP-1"', rendered)
        self.assertIn("default = true", rendered)
        self.assertIn('gaps_in = "4 6"', rendered)
        self.assertIn('layout = "master"', rendered)

    def test_rejects_unsafe_or_invalid_values(self):
        for payload in (
            {"name": "bad name", "workspace": "2", "values": {"default": True}},
            {"name": "x", "workspace": "2; os.execute()", "values": {"default": True}},
            {"name": "x", "workspace": "2", "values": {"layout": "unknown"}},
            {"name": "x", "workspace": "2", "values": {"on_created_empty": "rm -rf /"}},
            {"name": "x", "workspace": "2", "values": {"gaps_out": "1; os.execute()"}},
            {"name": "x", "workspace": "2", "values": {"border_size": 99}},
        ):
            with self.subTest(payload=payload), self.assertRaises(ModuleError):
                rules._validate(payload)

    def test_save_and_delete_use_managed_block_and_backup(self):
        original = "-- user config\n"
        rule = {"name": "coding", "workspace": "name:coding", "values": {"persistent": True}}
        with patch.object(rules, "read_config", return_value=original), patch.object(
            rules, "save_config", return_value=Path("backup.bak")
        ) as save:
            self.assertEqual(rules.save_rule(rule), "backup.bak")
        config = save.call_args.args[0]
        self.assertTrue(config.startswith(original))
        self.assertIn(rules.BEGIN, config)
        with patch.object(rules, "read_config", return_value=config), patch.object(
            rules, "save_config", return_value=Path("backup2.bak")
        ) as save:
            self.assertEqual(rules.delete_rule(rules._read(config)[0]["id"]), "backup2.bak")
        self.assertNotIn("hl.workspace_rule", save.call_args.args[0])

    def test_duplicate_names_and_damaged_markers(self):
        config = rules._render([rules._validate({"name":"one","workspace":"1","values":{"default":True}})])
        with patch.object(rules, "read_config", return_value=config), patch.object(
            rules, "save_config", return_value=Path("backup")
        ):
            with self.assertRaises(ModuleError):
                rules.save_rule({"name":"one","workspace":"2","values":{"default":True}})
        with patch.object(rules, "read_config", return_value=rules.BEGIN + "\npartial"):
            with self.assertRaises(ModuleError):
                rules.list_rules()


if __name__ == "__main__":
    unittest.main()
