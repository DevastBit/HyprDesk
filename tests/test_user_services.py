import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import user_services as services
from module_manager import ModuleError


class UserServicesTests(unittest.TestCase):
    def test_list_combines_loaded_and_installed_units(self):
        def run(*args, **kwargs):
            if args[:2] == ("list-units", "--all"):
                return "alpha.service loaded active running Alpha\n"
            if args[:2] == ("list-unit-files", "--type=service"):
                return "beta.service disabled disabled\n"
            if args[:2] == ("show", "alpha.service"):
                return "Description=Alpha service\nLoadState=loaded\nActiveState=active\nSubState=running\nUnitFileState=enabled\nFragmentPath=/usr/lib/systemd/user/alpha.service\n"
            if args[:2] == ("show", "beta.service"):
                return "Description=Beta service\nLoadState=loaded\nActiveState=inactive\nSubState=dead\nUnitFileState=disabled\n"
            raise AssertionError(args)

        with patch.object(services, "_run", side_effect=run):
            rows = services.list_services()
        self.assertEqual([row["name"] for row in rows], ["alpha.service", "beta.service"])
        self.assertEqual(rows[0]["active_state"], "active")
        self.assertEqual(rows[1]["unit_file_state"], "disabled")

    def test_actions_are_allowlisted_and_unit_validated(self):
        with patch.object(services, "_show", return_value={"LoadState": "loaded"}), patch.object(
            services, "_run", return_value=""
        ) as run:
            self.assertIn("Start requested", services.service_action("alpha.service", "start"))
            run.assert_called_once_with("start", "alpha.service")
            with self.assertRaises(ModuleError):
                services.service_action("alpha.service", "kill")
            with self.assertRaises(ModuleError):
                services.service_action("bad;command", "start")

    def test_masked_units_cannot_be_changed(self):
        with patch.object(services, "_show", return_value={"LoadState": "masked"}), patch.object(
            services, "_run"
        ) as run:
            with self.assertRaises(ModuleError):
                services.service_action("alpha.service", "start")
            run.assert_not_called()

    def test_logs_bound_line_count_and_unit_name(self):
        with patch("user_services.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = "log"
            self.assertEqual(services.service_logs("alpha.service", 20), "log")
            self.assertEqual(run.call_args.args[0][-3:], ["20", "--no-pager", "--output=short-iso"])
            with self.assertRaises(ModuleError):
                services.service_logs("alpha.service", 0)


if __name__ == "__main__":
    unittest.main()
