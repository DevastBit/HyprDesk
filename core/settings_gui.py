from __future__ import annotations

import sys
from pathlib import Path

from module_manager import (
    ModuleManager,
    ModuleError,
    load_global_settings,
    open_editor,
    save_global_settings,
)


def main(root: Path) -> int:
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk, GLib
    except (ImportError, ValueError):
        print("HyprDesk Settings requires GTK 3 introspection (python-gobject).", file=sys.stderr)
        print("Use 'hyprdesk module list' and 'hyprdesk configure' in the meantime.", file=sys.stderr)
        return 2

    manager = ModuleManager(root)

    class SettingsWindow(Gtk.Window):
        def __init__(self):
            super().__init__(title="HyprDesk Settings")
            self.set_default_size(780, 560)
            self.set_border_width(18)
            self.connect("destroy", Gtk.main_quit)

            outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
            self.add(outer)

            header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            title = Gtk.Label()
            title.set_markup("<span size='x-large' weight='bold'>HyprDesk Settings</span>")
            title.set_xalign(0)
            header.pack_start(title, True, True, 0)
            refresh = Gtk.Button(label="Refresh")
            refresh.connect("clicked", lambda *_: self.populate())
            header.pack_end(refresh, False, False, 0)
            outer.pack_start(header, False, False, 0)

            subtitle = Gtk.Label(label="Tools and preferences for your Noctalia + Hyprland desktop.")
            subtitle.set_xalign(0)
            outer.pack_start(subtitle, False, False, 0)

            self.list_box = Gtk.ListBox()
            self.list_box.set_selection_mode(Gtk.SelectionMode.NONE)
            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scroll.add(self.list_box)
            outer.pack_start(scroll, True, True, 0)

            footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            preferences = Gtk.Button(label="Preferences")
            preferences.connect("clicked", self.open_preferences)
            footer.pack_start(preferences, False, False, 0)
            close = Gtk.Button(label="Close")
            close.connect("clicked", lambda *_: self.destroy())
            footer.pack_end(close, False, False, 0)
            outer.pack_start(footer, False, False, 0)
            self.populate()

        def populate(self):
            for child in self.list_box.get_children():
                self.list_box.remove(child)
            try:
                modules = manager.status()
            except ModuleError as error:
                self.list_box.add(Gtk.Label(label=str(error)))
                self.show_all()
                return

            if not modules:
                empty = Gtk.Label(label="No modules are registered yet.")
                empty.set_margin_top(30)
                self.list_box.add(empty)

            for module_id, info in modules.items():
                row = Gtk.ListBoxRow()
                line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
                line.set_border_width(12)
                details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                name = Gtk.Label()
                name.set_markup(f"<b>{GLib.markup_escape_text(info['name'])}</b>")
                name.set_xalign(0)
                description = Gtk.Label(label=info["description"])
                description.set_xalign(0)
                description.set_line_wrap(True)
                details.pack_start(name, False, False, 0)
                details.pack_start(description, False, False, 0)
                line.pack_start(details, True, True, 0)

                configure = Gtk.Button(label="Configure")
                configure.connect("clicked", self.configure_module, module_id)
                line.pack_end(configure, False, False, 0)

                toggle = Gtk.Switch()
                toggle.set_active(info["enabled"])
                toggle.connect("notify::active", self.toggle_module, module_id)
                line.pack_end(toggle, False, False, 0)

                row.add(line)
                self.list_box.add(row)
            self.show_all()

        def toggle_module(self, widget, _property, module_id):
            try:
                if widget.get_active():
                    manager.enable(module_id)
                else:
                    manager.disable(module_id)
            except ModuleError as error:
                self.show_error("Module operation failed", error)
                self.populate()

        def configure_module(self, _button, module_id):
            try:
                open_editor(manager.configure(module_id))
            except ModuleError as error:
                self.show_error("Could not open module settings", error)

        def open_preferences(self, _button):
            try:
                settings = load_global_settings()
            except ModuleError as error:
                self.show_error("Could not read preferences", error)
                return

            dialog = Gtk.Dialog(
                title="HyprDesk Preferences",
                transient_for=self,
                flags=Gtk.DialogFlags.MODAL,
            )
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.add_button("Save", Gtk.ResponseType.OK)
            dialog.set_default_size(460, 420)
            area = dialog.get_content_area()
            area.set_border_width(18)
            area.set_spacing(12)

            theme_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            theme_label = Gtk.Label(label="Appearance")
            theme_label.set_xalign(0)
            theme_row.pack_start(theme_label, True, True, 0)
            theme = Gtk.ComboBoxText()
            for value, label in (("system", "Follow system"), ("dark", "Dark"), ("light", "Light")):
                theme.append(value, label)
            theme.set_active_id(settings["appearance"]["theme"])
            theme_row.pack_end(theme, False, False, 0)
            area.pack_start(theme_row, False, False, 0)

            accent_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            accent_label = Gtk.Label(label="Accent color")
            accent_label.set_xalign(0)
            accent_row.pack_start(accent_label, True, True, 0)
            accent = Gtk.ComboBoxText()
            for value in ("blue", "purple", "green", "orange", "red"):
                accent.append(value, value.title())
            accent.set_active_id(settings["appearance"]["accent_color"])
            accent_row.pack_end(accent, False, False, 0)
            area.pack_start(accent_row, False, False, 0)

            compact = Gtk.CheckButton(label="Compact settings layout")
            compact.set_active(settings["appearance"]["compact_mode"])
            area.pack_start(compact, False, False, 0)

            confirm = Gtk.CheckButton(label="Confirm module enable and disable actions")
            confirm.set_active(settings["behavior"]["confirm_module_changes"])
            area.pack_start(confirm, False, False, 0)

            restore = Gtk.CheckButton(label="Restore managed changes when removing modules")
            restore.set_active(settings["behavior"]["restore_previous_state_on_uninstall"])
            area.pack_start(restore, False, False, 0)

            background = Gtk.CheckButton(label="Allow optional background services")
            background.set_active(settings["performance"]["start_background_services"])
            area.pack_start(background, False, False, 0)

            note = Gtk.Label(label="Background services are disabled by default to keep resource use low.")
            note.set_xalign(0)
            note.set_line_wrap(True)
            area.pack_start(note, False, False, 0)
            dialog.show_all()
            response = dialog.run()
            if response == Gtk.ResponseType.OK:
                settings["appearance"]["theme"] = theme.get_active_id() or "system"
                settings["appearance"]["accent_color"] = accent.get_active_id() or "blue"
                settings["appearance"]["compact_mode"] = compact.get_active()
                settings["behavior"]["confirm_module_changes"] = confirm.get_active()
                settings["behavior"]["restore_previous_state_on_uninstall"] = restore.get_active()
                settings["performance"]["start_background_services"] = background.get_active()
                try:
                    save_global_settings(settings)
                except ModuleError as error:
                    self.show_error("Could not save preferences", error)
            dialog.destroy()

        def show_error(self, heading, error):
            dialog = Gtk.MessageDialog(
                transient_for=self,
                flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.ERROR,
                buttons=Gtk.ButtonsType.CLOSE,
                text=heading,
            )
            dialog.format_secondary_text(str(error))
            dialog.run()
            dialog.destroy()

    window = SettingsWindow()
    window.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]).resolve()))
