from __future__ import annotations

import sys
from pathlib import Path

from module_manager import ModuleManager, ModuleError, open_editor


def main(root: Path) -> int:
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
    except (ImportError, ValueError):
        print("HyprDesk Settings requires GTK 3 introspection (python-gobject).", file=sys.stderr)
        print("Use 'hyprdesk module list' and 'hyprdesk configure' in the meantime.", file=sys.stderr)
        return 2

    manager = ModuleManager(root)

    class SettingsWindow(Gtk.Window):
        def __init__(self):
            super().__init__(title="HyprDesk Settings")
            self.set_default_size(760, 540)
            self.set_border_width(18)
            self.connect("destroy", Gtk.main_quit)

            outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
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

            subtitle = Gtk.Label(label="Manage tools built on Noctalia and Hyprland.")
            subtitle.set_xalign(0)
            outer.pack_start(subtitle, False, False, 0)

            self.list_box = Gtk.ListBox()
            self.list_box.set_selection_mode(Gtk.SelectionMode.NONE)
            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scroll.add(self.list_box)
            outer.pack_start(scroll, True, True, 0)

            footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            global_settings = Gtk.Button(label="Global settings")
            global_settings.connect("clicked", self.open_global_settings)
            footer.pack_start(global_settings, False, False, 0)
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
                name.set_markup(f"<b>{GLib_MARKUP(info['name'])}</b>")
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
                dialog = Gtk.MessageDialog(
                    transient_for=self,
                    flags=Gtk.DialogFlags.MODAL,
                    message_type=Gtk.MessageType.ERROR,
                    buttons=Gtk.ButtonsType.CLOSE,
                    text="Module operation failed",
                )
                dialog.format_secondary_text(str(error))
                dialog.run()
                dialog.destroy()
                self.populate()

        def configure_module(self, _button, module_id):
            try:
                open_editor(manager.configure(module_id))
            except ModuleError as error:
                self.show_error(error)

        def open_global_settings(self, _button):
            try:
                open_editor(manager.configure())
            except ModuleError as error:
                self.show_error(error)

        def show_error(self, error):
            dialog = Gtk.MessageDialog(
                transient_for=self,
                flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.ERROR,
                buttons=Gtk.ButtonsType.CLOSE,
                text="Could not open settings",
            )
            dialog.format_secondary_text(str(error))
            dialog.run()
            dialog.destroy()

    from gi.repository import GLib
    def GLib_MARKUP(value: str) -> str:
        return GLib.markup_escape_text(value)

    window = SettingsWindow()
    window.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]).resolve()))
