import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import device_settings as settings
from module_manager import ModuleError


class DeviceSettingsTests(unittest.TestCase):
    def test_validates_connected_devices_and_values(self):
        devices = [{"name": "USB Mouse"}]
        with patch.object(settings, "list_input_devices", return_value=devices):
            name, values = settings._validate("USB Mouse", {
                "sensitivity": -0.25, "natural_scroll": True, "enabled": True,
                "accel_profile": "flat",
            })
        self.assertEqual(name, "USB Mouse")
        self.assertEqual(values["sensitivity"], -0.25)
        with patch.object(settings, "list_input_devices", return_value=devices):
            with self.assertRaises(ModuleError):
                settings._validate("Missing Device", {"enabled": False})
            with self.assertRaises(ModuleError):
                settings._validate("USB Mouse", {"sensitivity": 2})

    def test_renders_device_name_as_escaped_lua_string(self):
        with patch.object(settings, "list_input_devices", return_value=[{"name": 'USB "Mouse"'}]):
            name, values = settings._validate('USB "Mouse"', {"enabled": True})
        rendered = settings._render({name: values})
        self.assertIn('hl.device({ name = "USB \\"Mouse\\""', rendered)

    def test_save_and_delete_managed_device_block(self):
        original = "-- user config\n"
        with patch.object(settings, "list_input_devices", return_value=[{"name":"Mouse"}]), patch.object(
            settings, "read_config", return_value=original
        ), patch.object(settings, "save_config", return_value=Path("backup.bak")) as save:
            self.assertEqual(settings.save_device_settings("Mouse", {"enabled": False}), "backup.bak")
        config = save.call_args.args[0]
        self.assertIn(settings.BEGIN, config)
        with patch.object(settings, "list_input_devices", return_value=[{"name":"Mouse"}]), patch.object(
            settings, "read_config", return_value=config
        ), patch.object(settings, "save_config", return_value=Path("backup2.bak")) as save:
            self.assertEqual(settings.delete_device_settings("Mouse"), "backup2.bak")
        self.assertNotIn("hl.device", save.call_args.args[0])


    def test_saved_profiles_can_be_read_when_device_is_disconnected(self):
        config = settings._render({"Offline Keyboard": {"enabled": True}})
        with patch.object(settings, "read_config", return_value=config), patch.object(
            settings, "list_input_devices", return_value=[]
        ):
            self.assertEqual(settings.list_device_settings()["Offline Keyboard"]["enabled"], True)


if __name__ == "__main__":
    unittest.main()
