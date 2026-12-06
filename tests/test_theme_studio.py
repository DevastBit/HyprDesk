from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import theme_studio  # noqa: E402


class ThemeStudioTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.builtin = base / "builtin"
        self.user_themes = base / "data" / "themes"
        self.config = base / "config"
        self.backups = base / "backups"
        self.state = base / "data"
        theme = self.builtin / "macos"
        (theme / "palettes").mkdir(parents=True)
        source = Path(__file__).resolve().parents[1] / "theme" / "macos" / "palettes" / "macOS.json"
        (theme / "palettes" / "macOS.json").write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
        for name, value in (
            ("_BUILTIN", self.builtin),
            ("_THEMES", self.user_themes),
            ("_CONFIG", self.config),
            ("_BACKUPS", self.backups),
            ("_DATA", self.state),
        ):
            self.patch = patch.object(theme_studio, name, value)
            self.patch.start()
            self.addCleanup(self.patch.stop)

    def test_lists_builtin_macos_theme(self):
        themes = theme_studio.list_themes()
        self.assertEqual([item["id"] for item in themes], ["macos"])
        self.assertEqual(themes[0]["source"], "Built-in")

    def test_loads_both_palette_variants_and_validates_roles(self):
        dark = theme_studio.load_theme_palette("macos", "dark")
        light = theme_studio.load_theme_palette("macos", "light")
        self.assertEqual(dark["primary"], "#0A84FF")
        self.assertEqual(light["primary"], "#007AFF")
        with self.assertRaises(theme_studio.ThemeStudioError):
            theme_studio.load_theme_palette("macos", "system")

    def test_saving_builtin_palette_creates_user_copy_and_backup(self):
        palette = theme_studio.load_theme_palette("macos", "dark")
        palette["primary"] = "#112233"
        saved = theme_studio.save_theme_palette("macos", "dark", json.dumps(palette))
        self.assertTrue(saved.is_relative_to(self.user_themes))
        self.assertEqual(theme_studio.load_theme_palette("macos", "dark")["primary"], "#112233")
        self.assertTrue(list(self.backups.rglob("macOS.json")))

    def test_rejects_invalid_color_without_writing(self):
        palette = theme_studio.load_theme_palette("macos", "dark")
        palette["primary"] = "blue"
        with self.assertRaises(theme_studio.ThemeStudioError):
            theme_studio.save_theme_palette("macos", "dark", json.dumps(palette))
        self.assertEqual(theme_studio.load_theme_palette("macos", "dark")["primary"], "#0A84FF")

    def test_apply_writes_gtk3_and_gtk4_stylesheets_and_active_state(self):
        result = theme_studio.apply_theme("macos", "dark")
        gtk3 = self.config / "gtk-3.0" / "gtk.css"
        gtk4 = self.config / "gtk-4.0" / "gtk.css"
        self.assertTrue(gtk3.is_file())
        self.assertTrue(gtk4.is_file())
        self.assertIn("#0A84FF", gtk3.read_text(encoding="utf-8"))
        self.assertEqual(result["mode"], "dark")
        self.assertEqual(theme_studio.active_theme(), {"theme": "macos", "mode": "dark"})
        noctalia_palette = self.config / "noctalia" / "palettes" / "macOS.json"
        self.assertTrue(noctalia_palette.is_file())
        self.assertIn("#0A84FF", noctalia_palette.read_text(encoding="utf-8"))


    def test_apply_installs_separate_noctalia_override_and_preserves_main_config(self):
        theme = self.builtin / "macos"
        (theme / "macos.toml").write_text('[dock]\nicon_size = 52\n', encoding="utf-8")
        noctalia = self.config / "noctalia"
        noctalia.mkdir(parents=True)
        main_config = noctalia / "config.toml"
        main_config.write_text('[bar]\nthickness = 28\n', encoding="utf-8")
        theme_studio.apply_theme("macos", "dark")
        override = noctalia / "99-hyprdesk-macos.toml"
        self.assertEqual(override.read_text(encoding="utf-8"), '[dock]\nicon_size = 52\n')
        self.assertEqual(main_config.read_text(encoding="utf-8"), '[bar]\nthickness = 28\n')

    def test_create_theme_creates_independent_user_package(self):
        theme_id = theme_studio.create_theme("Ocean Blue")
        self.assertEqual(theme_id, "ocean-blue")
        self.assertTrue((self.user_themes / theme_id / "palettes" / "macOS.json").is_file())
        self.assertEqual(theme_studio.list_themes()[-1]["source"], "User")
        self.assertEqual(theme_studio.list_themes()[-1]["name"], "Ocean Blue")
        self.assertEqual(theme_studio.load_theme_palette(theme_id, "dark")["primary"], "#0A84FF")

    def test_duplicate_builtin_theme_creates_independent_copy(self):
        theme_id = theme_studio.duplicate_theme("macos", "Midnight Copy")
        self.assertEqual(theme_id, "midnight-copy")
        self.assertTrue((self.user_themes / theme_id / "palettes" / "macOS.json").is_file())
        self.assertEqual(theme_studio.load_theme_palette("macos", "dark")["primary"], "#0A84FF")

    def test_theme_file_editor_reads_saves_and_backs_up_files(self):
        content = theme_studio.read_theme_file("macos", "palettes/macOS.json")
        data = json.loads(content)
        data["dark"]["primary"] = "#123456"
        saved = theme_studio.save_theme_file("macos", "palettes/macOS.json", json.dumps(data, indent=2))
        self.assertTrue(saved.is_relative_to(self.user_themes))
        self.assertEqual(json.loads(theme_studio.read_theme_file("macos", "palettes/macOS.json"))["dark"]["primary"], "#123456")
        self.assertTrue(list(self.backups.rglob("macOS.json")))

    def test_theme_file_editor_rejects_unsafe_paths_and_invalid_sources(self):
        with self.assertRaises(theme_studio.ThemeStudioError):
            theme_studio.read_theme_file("macos", "../outside.json")
        with self.assertRaises(theme_studio.ThemeStudioError):
            theme_studio.save_theme_file("macos", "palettes/macOS.json", "{invalid")
        theme_dir = self.builtin / "macos"
        (theme_dir / "settings.toml").write_text("enabled = true\\n", encoding="utf-8")
        (theme_dir / "style.css").write_text("button { color: red; }\\n", encoding="utf-8")
        with self.assertRaises(theme_studio.ThemeStudioError):
            theme_studio.save_theme_file("macos", "settings.toml", "enabled = [")
        with self.assertRaises(theme_studio.ThemeStudioError):
            theme_studio.save_theme_file("macos", "style.css", "button { color: red;")


if __name__ == "__main__":
    unittest.main()
