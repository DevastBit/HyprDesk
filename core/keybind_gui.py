from __future__ import annotations

import subprocess
import sys

from module_manager import ModuleError
from visual_keybinds import (
    add_keybind,
    delete_keybind,
    list_keybinds,
    update_keybind,
    integration_installed,
    describe_binding,
)


def main() -> int:
    try:
        import gi
        gi.require_version("Gdk", "3.0")
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
    except (ImportError, ValueError):
        print("Visual Keybind Manager requires GTK 3 introspection (python-gobject).", file=sys.stderr)
        return 2

    settings = Gtk.Settings.get_default()
    try:
        color_scheme = subprocess.run(
            ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
            check=False, capture_output=True, text=True, timeout=2,
        ).stdout.strip().strip("'")
        if color_scheme == "prefer-dark":
            settings.set_property("gtk-application-prefer-dark-theme", True)
        elif color_scheme == "prefer-light":
            settings.set_property("gtk-application-prefer-dark-theme", False)
    except (OSError, subprocess.TimeoutExpired):
        pass

    class KeybindWindow(Gtk.Window):
        def __init__(self):
            super().__init__(title="HyprDesk — Visual Keybind Manager")
            self.set_default_size(920, 620)
            self.set_border_width(12)
            self.connect("destroy", Gtk.main_quit)
            self.rows = []

            headerbar = Gtk.HeaderBar()
            headerbar.set_show_close_button(True)
            headerbar.set_title("Visual Keybind Manager")
            headerbar.set_subtitle("Inspect and manage Hyprland shortcuts")
            self.set_titlebar(headerbar)

            outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            self.add(outer)
            header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            add_button = Gtk.Button(label="Add shortcut")
            add_button.connect("clicked", self.add_dialog)
            header.pack_end(add_button, False, False, 0)
            refresh = Gtk.Button(label="Refresh")
            refresh.connect("clicked", lambda *_: self.refresh())
            header.pack_end(refresh, False, False, 0)
            outer.pack_start(header, False, False, 0)

            self.search = Gtk.SearchEntry()
            self.search.set_placeholder_text("Search shortcuts, actions and descriptions")
            self.search.connect("search-changed", lambda *_: self.filter_rows())
            outer.pack_start(self.search, False, False, 0)

            self.store = Gtk.ListStore(str, str, str, str, str, str, str, bool, str, str, str, str)
            self.tree = Gtk.TreeView(model=self.store)
            for title_text, index, width in (
                ("Shortcut", 0, 180), ("What it does", 1, 240),
                ("Dispatcher / arguments", 2, 260), ("Description", 3, 220),
                ("Source", 4, 100), ("Submap", 5, 100), ("Status", 6, 130),
            ):
                renderer = Gtk.CellRendererText()
                column = Gtk.TreeViewColumn(title_text, renderer, text=index)
                column.set_resizable(True)
                column.set_min_width(width)
                self.tree.append_column(column)
            self.tree.get_selection().set_mode(Gtk.SelectionMode.SINGLE)
            self.tree.connect("row-activated", self.edit_selected)
            scroller = Gtk.ScrolledWindow()
            scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
            scroller.add(self.tree)
            outer.pack_start(scroller, True, True, 0)

            actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.status = Gtk.Label(label="Active Hyprland shortcuts are shown read-only; HyprDesk shortcuts can be edited.")
            self.status.set_xalign(0)
            self.status.set_line_wrap(True)
            actions.pack_start(self.status, True, True, 0)
            self.edit_button = Gtk.Button(label="Edit")
            self.edit_button.connect("clicked", self.edit_selected)
            actions.pack_end(self.edit_button, False, False, 0)
            self.remove_button = Gtk.Button(label="Delete")
            self.remove_button.get_style_context().add_class("destructive-action")
            self.remove_button.connect("clicked", self.delete_selected)
            actions.pack_end(self.remove_button, False, False, 0)
            close_button = Gtk.Button(label="Close")
            close_button.connect("clicked", lambda *_: self.destroy())
            actions.pack_end(close_button, False, False, 0)
            outer.pack_start(actions, False, False, 0)
            self.tree.get_selection().connect("changed", self.selection_changed)
            self.refresh()

        def refresh(self):
            try:
                self.rows = list_keybinds()
            except ModuleError as error:
                self.show_error("Could not read keybinds", error)
                self.rows = []
            self.filter_rows()
            self.selection_changed(self.tree.get_selection())

        def filter_rows(self):
            query = self.search.get_text().casefold().strip()
            self.store.clear()
            for item in self.rows:
                action, details = describe_binding(
                    item.get("dispatcher", ""), item.get("args", ""), item.get("description", "")
                )
                dispatcher = item.get("dispatcher", "")
                command = (
                    "Lua callback (opaque)" if dispatcher == "__lua"
                    else dispatcher + ((" " + item.get("args", "")) if item.get("args", "") else "")
                )
                values = [
                    item.get("key", ""),
                    action,
                    command,
                    item.get("description", ""),
                    item.get("source", ""),
                    item.get("submap", ""),
                    "Overridden" if item.get("conflict") else (
                        "Overrides " + item.get("replaces_key", "") if item.get("managed") and item.get("replaces_key")
                        else "Managed active" if item.get("managed") and item.get("active")
                        else "Managed inactive" if item.get("managed")
                        else "Active"
                    ),
                    bool(item.get("managed")),
                    item.get("id", ""),
                    details,
                    item.get("dispatcher", ""),
                    item.get("args", ""),
                ]
                searchable = " ".join(str(value) for value in values[:7]).casefold()
                if not query or query in searchable:
                    self.store.append(values)

        def selected(self):
            model, iterator = self.tree.get_selection().get_selected()
            if iterator is None:
                return None
            return {
                "key": model.get_value(iterator, 0),
                "dispatcher": model.get_value(iterator, 10),
                "args": model.get_value(iterator, 11),
                "description": model.get_value(iterator, 3),
                "source": model.get_value(iterator, 4),
                "submap": model.get_value(iterator, 5),
                "status": model.get_value(iterator, 6),
                "managed": model.get_value(iterator, 7),
                "id": model.get_value(iterator, 8),
                "details": model.get_value(iterator, 9),
                "action": model.get_value(iterator, 1),
            }

        def selection_changed(self, _selection):
            item = self.selected()
            editable = item is not None
            self.edit_button.set_sensitive(editable)
            self.edit_button.set_label("Edit" if item and item["managed"] else "Override")
            self.remove_button.set_sensitive(bool(item and item["managed"]))
            if item:
                self.status.set_text(item["action"] + " — " + item["details"])
            else:
                self.status.set_text("Select a shortcut to see what it does. Active Hyprland shortcuts are read-only; HyprDesk shortcuts can be edited.")

        def add_dialog(self, _button):
            self.show_editor(None)

        def edit_selected(self, _button, *_args):
            item = self.selected()
            if item:
                self.show_editor(item)

        def show_editor(self, item):
            dialog = Gtk.Dialog(
                title="Edit shortcut" if item else "Add shortcut",
                transient_for=self, flags=Gtk.DialogFlags.MODAL,
            )
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.add_button("Save", Gtk.ResponseType.OK)
            dialog.set_default_size(500, 360)
            area = dialog.get_content_area()
            area.set_border_width(16)
            area.set_spacing(8)
            fields = {}
            specs = [
                ("id", "Internal ID", "my-shortcut"),
                ("key", "Shortcut", "SUPER + ALT + K"),
                ("dispatcher", "Action type", "exec"),
                ("args", "Command / arguments", "kitty"),
                ("description", "Description", "Open terminal"),
            ]
            for key, label_text, placeholder in specs:
                label = Gtk.Label(label=label_text)
                label.set_xalign(0)
                area.pack_start(label, False, False, 0)
                entry = Gtk.Entry()
                entry.set_placeholder_text(placeholder)
                if item and key in item:
                    entry.set_text(str(item[key]))
                if item and not item["managed"] and item.get("dispatcher") == "__lua":
                    if key == "dispatcher":
                        entry.set_text("exec")
                    elif key == "args":
                        entry.set_text("")
                if item and key == "id" and not item["managed"]:
                    entry.set_text("override-" + str(item["id"]))
                if item and key == "id" and item["managed"]:
                    entry.set_sensitive(False)
                fields[key] = entry
                if key == "key":
                    key_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                    key_row.pack_start(entry, True, True, 0)
                    capture = Gtk.Button(label="Capture")
                    capture.connect("clicked", self.capture_shortcut, entry)
                    key_row.pack_end(capture, False, False, 0)
                    area.pack_start(key_row, False, False, 0)
                else:
                    area.pack_start(entry, False, False, 0)
            hint = Gtk.Label(label="Use a Hyprland dispatcher such as exec, killactive, togglefloating, fullscreen, workspace or movefocus. Separate arguments with spaces; shell quoting is supported.")
            hint.set_xalign(0)
            hint.set_line_wrap(True)
            area.pack_start(hint, False, False, 6)
            dialog.show_all()
            if dialog.run() == Gtk.ResponseType.OK:
                values = {key: widget.get_text() for key, widget in fields.items()}
                try:
                    if item and item["managed"]:
                        allow_conflict = item["key"] != values["key"]
                        if allow_conflict and not self.confirm_override():
                            dialog.destroy()
                            return
                        update_keybind(item["id"], values, allow_conflict=allow_conflict)
                    elif item:
                        if not self.confirm_override():
                            dialog.destroy()
                            return
                        values["replaces_key"] = item["key"]
                        add_keybind(values, allow_conflict=True)
                    else:
                        add_keybind(values)
                    self.status.set_text(
                        "Shortcut saved and applied." if integration_installed()
                        else "Shortcut saved. Enable the Visual Keybind Manager module to apply it."
                    )
                    self.refresh()
                except (ModuleError, ValueError) as error:
                    self.show_error("Could not save shortcut", error)
            dialog.destroy()

        def capture_shortcut(self, _button, target):
            from gi.repository import Gdk
            dialog = Gtk.Dialog(title="Capture shortcut", transient_for=self, flags=Gtk.DialogFlags.MODAL)
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.set_default_size(360, 140)
            area = dialog.get_content_area()
            area.set_border_width(16)
            prompt = Gtk.Label(label="Press the key combination you want to assign.")
            prompt.set_line_wrap(True)
            area.pack_start(prompt, True, True, 0)
            capture_area = Gtk.EventBox()
            capture_area.set_can_focus(True)
            capture_area.add(Gtk.Label(label="Waiting for shortcut…"))
            area.pack_start(capture_area, True, True, 0)

            def on_key_press(_widget, event):
                name = Gdk.keyval_name(event.keyval)
                if not name or name in ("Shift_L", "Shift_R", "Control_L", "Control_R",
                                        "Alt_L", "Alt_R", "Super_L", "Super_R", "Meta_L", "Meta_R"):
                    return True
                modifiers = []
                for mask, label in ((Gdk.ModifierType.SHIFT_MASK, "SHIFT"),
                                    (Gdk.ModifierType.CONTROL_MASK, "CTRL"),
                                    (Gdk.ModifierType.ALT_MASK, "ALT"),
                                    (Gdk.ModifierType.SUPER_MASK, "SUPER")):
                    if event.state & mask:
                        modifiers.append(label)
                target.set_text(" + ".join([*modifiers, name]))
                dialog.response(Gtk.ResponseType.OK)
                return True

            capture_area.connect("key-press-event", on_key_press)
            dialog.show_all()
            capture_area.grab_focus()
            dialog.run()
            dialog.destroy()

        def confirm_override(self):
            dialog = Gtk.MessageDialog(
                transient_for=self, flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.WARNING,
                buttons=Gtk.ButtonsType.NONE,
                text="Override an existing Hyprland shortcut?",
            )
            dialog.format_secondary_text(
                "HyprDesk will unbind the original shortcut and any conflicting destination shortcut after your normal config loads, then install the new action. Your original config is not edited; deleting or disabling the override restores the original bindings."
            )
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.add_button("Override", Gtk.ResponseType.OK)
            accepted = dialog.run() == Gtk.ResponseType.OK
            dialog.destroy()
            return accepted

        def delete_selected(self, _button):
            item = self.selected()
            if not item or not item["managed"]:
                return
            dialog = Gtk.MessageDialog(
                transient_for=self, flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.WARNING,
                buttons=Gtk.ButtonsType.CANCEL,
                text="Delete this HyprDesk shortcut?",
            )
            dialog.format_secondary_text(
                "Only the selected HyprDesk-managed shortcut will be removed. If it overrides an existing shortcut, the original binding is restored on reload."
            )
            dialog.add_button("Delete", Gtk.ResponseType.OK)
            if dialog.run() == Gtk.ResponseType.OK:
                try:
                    delete_keybind(item["id"])
                    self.status.set_text(
                        "Shortcut deleted and Hyprland reloaded." if integration_installed()
                        else "Saved shortcut deleted."
                    )
                    self.refresh()
                except ModuleError as error:
                    self.show_error("Could not delete shortcut", error)
            dialog.destroy()

        def show_error(self, title_text, error):
            dialog = Gtk.MessageDialog(
                transient_for=self, flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.ERROR,
                buttons=Gtk.ButtonsType.CLOSE, text=title_text,
            )
            dialog.format_secondary_text(str(error))
            dialog.run()
            dialog.destroy()

    window = KeybindWindow()
    window.show_all()
    Gtk.main()
    return 0
