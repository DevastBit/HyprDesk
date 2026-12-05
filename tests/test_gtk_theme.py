from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import gtk_theme  # noqa: E402

try:
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk, Gdk
except (ImportError, ValueError):
    Gtk = Gdk = None


class NoctaliaThemeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.palette_path = Path(self.temp.name) / "noctalia-palette.json"
        self.palette = {
            "dark": True,
            "surface": "#202127",
            "on_surface": "#e6e1e9",
            "on_surface_variant": "#c8c3cc",
            "surface_container": "#2b2930",
            "surface_container_low": "#25232a",
            "surface_container_high": "#35323a",
            "surface_container_highest": "#403d46",
            "primary": "#d0bcff",
            "on_primary": "#381e72",
            "primary_container": "#4f378b",
            "on_primary_container": "#eaddff",
            "secondary": "#c9c1dc",
            "on_secondary": "#332d41",
            "secondary_container": "#4a4458",
            "on_secondary_container": "#e5def7",
            "tertiary": "#efb8c8",
            "on_tertiary": "#492532",
            "tertiary_container": "#633b48",
            "on_tertiary_container": "#ffd9e2",
            "error": "#f2b8b5",
            "on_error": "#601410",
            "error_container": "#8c1d18",
            "on_error_container": "#f9dedc",
            "outline_variant": "#49454f",
            "shadow": "#000000",
            "scrim": "#000000",
            "hover": "#403b49",
            "on_hover": "#f1eaff",
        }
        self.path_patch = patch.object(gtk_theme, "_PALETTE_PATH", self.palette_path)
        self.path_patch.start()
        self.addCleanup(self.path_patch.stop)

    def test_palette_round_trip_preserves_every_noctalia_role(self):
        saved = gtk_theme.save_noctalia_palette(json.dumps(self.palette))
        self.assertEqual(saved, self.palette_path)
        loaded = gtk_theme.load_noctalia_palette()
        for role, value in self.palette.items():
            self.assertEqual(loaded[role], value)

    def test_missing_optional_roles_are_safely_derived(self):
        reduced = {key: self.palette[key] for key in gtk_theme._REQUIRED_ROLES}
        gtk_theme.save_noctalia_palette(json.dumps(reduced))
        loaded = gtk_theme.load_noctalia_palette()
        self.assertEqual(loaded["surface_container_high"], reduced["surface_container"])
        self.assertEqual(loaded["on_primary_container"], reduced["on_primary"])

    def test_rejects_invalid_required_color(self):
        invalid = dict(self.palette, surface="white")
        with self.assertRaises(ValueError):
            gtk_theme.save_noctalia_palette(json.dumps(invalid))

    def test_watcher_reloads_when_noctalia_palette_cache_changes(self):
        class FakeGLib:
            callback = None
            interval = None
            @classmethod
            def timeout_add(cls, interval, callback):
                cls.interval = interval
                cls.callback = callback
                return 42

        with patch("gtk_theme.apply_noctalia_theme") as apply:
            self.assertEqual(gtk_theme.watch_noctalia_theme(None, None, FakeGLib, 750), 42)
            self.assertEqual(FakeGLib.interval, 750)
            updated = dict(self.palette, primary="#ff00aa")
            gtk_theme.save_noctalia_palette(json.dumps(updated))
            self.assertTrue(FakeGLib.callback())
            apply.assert_called_once_with(None, None)

    @unittest.skipIf(Gtk is None, "GTK 3 introspection is not installed")
    def test_full_stylesheet_parses_and_installs_in_gtk(self):
        Gtk.init([])
        gtk_theme.save_noctalia_palette(json.dumps(self.palette))
        self.assertTrue(gtk_theme.apply_noctalia_theme(Gtk, Gdk))

    @unittest.skipIf(Gtk is None, "GTK 3 introspection is not installed")
    def test_fallback_theme_keeps_all_widgets_styled_before_first_sync(self):
        Gtk.init([])
        self.assertTrue(gtk_theme.apply_noctalia_theme(Gtk, Gdk))


    @unittest.skipIf(Gtk is None, "GTK 3 introspection is not installed")
    def test_sidebar_navigation_has_contrasting_palette_background_and_text(self):
        Gtk.init([])
        gtk_theme.save_noctalia_palette(json.dumps(self.palette))
        self.assertTrue(gtk_theme.apply_noctalia_theme(Gtk, Gdk))

        window = Gtk.Window()
        sidebar = Gtk.Box()
        sidebar.get_style_context().add_class("hd-sidebar")
        navigation = Gtk.ListBox()
        navigation.set_name("hd-navigation")
        row = Gtk.ListBoxRow()
        row.get_style_context().add_class("hd-nav")
        label = Gtk.Label(label="Modules")
        row.add(label)
        navigation.add(row)
        sidebar.pack_start(navigation, True, True, 0)
        window.add(sidebar)
        window.show_all()
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)

        background = row.get_style_context().get_background_color(Gtk.StateFlags.NORMAL)
        foreground = label.get_style_context().get_color(Gtk.StateFlags.NORMAL)
        self.assertAlmostEqual(background.red, int("25232a"[0:2], 16) / 255, delta=0.03)
        self.assertAlmostEqual(background.green, int("25232a"[2:4], 16) / 255, delta=0.03)
        self.assertAlmostEqual(foreground.red, int("e6e1e9"[0:2], 16) / 255, delta=0.03)

        navigation.select_row(row)
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        selected_background = row.get_style_context().get_background_color(Gtk.StateFlags.SELECTED)
        selected_foreground = label.get_style_context().get_color(Gtk.StateFlags.SELECTED)
        self.assertAlmostEqual(selected_background.red, int("4f378b"[0:2], 16) / 255, delta=0.03)
        self.assertAlmostEqual(selected_foreground.red, int("eaddff"[0:2], 16) / 255, delta=0.03)
        window.destroy()


if __name__ == "__main__":
    unittest.main()
