from __future__ import annotations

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
        from gi.repository import Gtk, Gdk, GLib
    except (ImportError, ValueError):
        print("Visual Keybind Manager requires GTK 3 introspection (python-gobject).", file=sys.stderr)
        return 2

    from gtk_theme import apply_noctalia_theme

    apply_noctalia_theme(Gtk, Gdk)
    from window_policy import install_floating_policy
    install_floating_policy(Gtk, GLib)

    class KeybindWindow(Gtk.Window):
        def __init__(self):
            super().__init__(title="HyprDesk — Visual Keybind Manager")
            self.set_default_size(920, 620)
            self.set_border_width(12)
            self.connect("destroy", Gtk.main_quit)
            self.set_decorated(False)
            self.rows = []

            outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            self.add(outer)
            header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            add_button = Gtk.Button(label="Add shortcut")
            add_button.connect("clicked", self.add_dialog)
            header.pack_end(add_button, False, False, 0)
            refresh = Gtk.Button(label="Refresh")
            refresh.connect("clicked", lambda *_: self.refresh())
            header.pack_end(refresh, False, False, 0)
            close_button = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.BUTTON)
            close_button.set_tooltip_text("Close Keybind Manager")
            close_button.get_style_context().add_class("destructive-action")
            close_button.connect("clicked", lambda *_: self.destroy())
            header.pack_end(close_button, False, False, 0)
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
                dispatcher = item.get("dispatcher", "")
                if not item.get("source_resolved", True) and dispatcher.startswith("HL.Dispatcher"):
                    action = "Action source not resolved"
                    details = "Hyprland exposes an internal dispatcher wrapper. The original Lua source was not matched."
                else:
                    action, details = describe_binding(
                        dispatcher, item.get("args", ""), item.get("description", "")
                    )
                expression = item.get("lua_expression") or item.get("source_expression", "")
                if item.get("action_kind") == "lua" and expression:
                    actions = item.get("callback_actions", [])
                    action = "Custom Lua callback" + (": " + ", ".join(actions) if actions else "")
                    details = "Lua source: " + expression.replace("\n", " ")[:700]
                command = expression or dispatcher + ((" " + item.get("args", "")) if item.get("args", "") else "")
                values = [
                    item.get("key", ""),
                    action,
                    command,
                    item.get("description", ""),
                    item.get("source", ""),
                    item.get("submap", ""),
                    "Overridden" if item.get("conflict") else (
                        "Managed active" if item.get("managed") and item.get("active")
                        else "Managed inactive" if item.get("managed")
                        else "Active"
                    ),
                    bool(item.get("managed")),
                    item.get("id", ""),
                    details,
                    dispatcher,
                    item.get("args", ""),
                ]
                searchable = " ".join(str(value) for value in values[:7]).casefold()
                if not query or query in searchable:
                    self.store.append(values)

        def selected(self):
            model, iterator = self.tree.get_selection().get_selected()
            if iterator is None:
                return None
            bind_id = model.get_value(iterator, 8)
            return next((dict(item) for item in self.rows if item.get("id") == bind_id), None)

        def selection_changed(self, _selection):
            item = self.selected()
            editable = item is not None
            self.edit_button.set_sensitive(editable)
            self.edit_button.set_label("Edit" if item and item.get("managed") else "Edit / Override")
            self.remove_button.set_sensitive(bool(item and item.get("managed")))
            if item:
                action, details = describe_binding(
                    item.get("dispatcher", ""), item.get("args", ""), item.get("description", "")
                )
                source = item.get("source_file", "")
                line = item.get("source_line", 0)
                source_note = f"Source: {source}:{line}" if source else "Source: live Hyprland bind data"
                self.status.set_text(f"{action} — {details} — {source_note}")
            else:
                self.status.set_text("Select a shortcut to inspect its action, source, submap and bind flags.")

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
            dialog.add_button("Save changes", Gtk.ResponseType.OK)
            dialog.set_default_size(680, 720)
            dialog.set_resizable(True)
            area = dialog.get_content_area()
            area.set_border_width(16)
            area.set_spacing(8)

            fields = {}
            defaults = {
                "id": ("Internal ID", "my-shortcut"),
                "key": ("Shortcut", "SUPER + ALT + K"),
                "dispatcher": ("Dispatcher", "exec_cmd"),
                "args": ("Command or dispatcher arguments", "kitty"),
                "submap": ("Submap", ""),
                "submap_reset": ("Submap reset target", "reset"),
                "description": ("What this shortcut does", "Open the terminal"),
            }
            initial = dict(item or {})
            if item and not item.get("managed") and not item.get("source_resolved"):
                raw = str(item.get("dispatcher", ""))
                initial["dispatcher"] = "exec_cmd" if "exec_cmd" in raw else "custom"
                initial["args"] = ""
                initial["lua_expression"] = ""
            if item and item.get("action_kind") == "command":
                initial["dispatcher"] = "exec_cmd"
                initial["lua_expression"] = ""
            elif item and item.get("action_kind") == "dispatcher":
                initial["lua_expression"] = ""
            if item and item.get("action_kind") == "lua":
                initial["dispatcher"] = "custom"
                initial["lua_expression"] = item.get("lua_expression", item.get("source_expression", ""))

            scroller = Gtk.ScrolledWindow()
            scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            body.set_border_width(4)
            scroller.add(body)
            area.pack_start(scroller, True, True, 0)

            for key, (label_text, placeholder) in defaults.items():
                label = Gtk.Label(label=label_text)
                label.set_xalign(0)
                body.pack_start(label, False, False, 0)
                entry = Gtk.Entry()
                entry.set_placeholder_text(placeholder)
                if key in initial:
                    entry.set_text(str(initial.get(key, "")))
                if key == "id" and item and item.get("managed"):
                    entry.set_sensitive(False)
                fields[key] = entry
                if key == "key":
                    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                    row.pack_start(entry, True, True, 0)
                    capture = Gtk.Button(label="Capture")
                    capture.connect("clicked", self.capture_shortcut, entry)
                    row.pack_end(capture, False, False, 0)
                    body.pack_start(row, False, False, 0)
                else:
                    body.pack_start(entry, False, False, 0)
                    if key == "dispatcher":
                        preset = Gtk.ComboBoxText()
                        for preset_id, preset_label in (
                            ("exec_cmd", "Run command"),
                            ("window.close", "Close focused window"),
                            ("window.float", "Toggle floating"),
                            ("window.fullscreen", "Toggle fullscreen"),
                            ("window.pseudo", "Toggle pseudo tiling"),
                            ("window.move", "Move window"),
                            ("window.resize", "Resize window"),
                            ("focus", "Change focus"),
                            ("layout", "Layout action"),
                            ("submap", "Switch submap"),
                            ("custom", "Custom Lua"),
                        ):
                            preset.append(preset_id, preset_label)
                        if entry.get_text() in {
                            "exec_cmd", "window.close", "window.float", "window.fullscreen",
                            "window.pseudo", "window.move", "window.resize", "focus",
                            "layout", "submap", "custom",
                        }:
                            preset.set_active_id(entry.get_text())
                        preset.connect(
                            "changed",
                            lambda combo, target=entry: (
                                target.set_text(combo.get_active_id())
                                if combo.get_active_id() else None
                            ),
                        )
                        body.pack_start(preset, False, False, 0)

            action_hint = Gtk.Label(
                label="Use a typed dispatcher such as exec_cmd, window.close, window.float, window.move, window.resize, focus, layout or submap. For commands, enter the complete command in the arguments field."
            )
            action_hint.set_xalign(0)
            action_hint.set_line_wrap(True)
            body.pack_start(action_hint, False, False, 4)

            flags_frame = Gtk.Frame(label="Bind flags")
            flags_grid = Gtk.Grid(column_spacing=14, row_spacing=6)
            flags_grid.set_border_width(10)
            flags_frame.add(flags_grid)
            flag_names = [
                ("locked", "Works while input is locked"),
                ("release", "Trigger on key release"),
                ("click", "Trigger on click release"),
                ("drag", "Trigger on drag"),
                ("long_press", "Trigger on long press"),
                ("repeating", "Repeat while held"),
                ("non_consuming", "Pass key to active app"),
                ("auto_consuming", "Consume only on success"),
                ("transparent", "Allow lower-priority binds"),
                ("ignore_mods", "Ignore extra modifiers"),
                ("mouse", "Mouse binding"),
                ("submap_universal", "Works in every submap"),
                ("dont_inhibit", "Do not inhibit"),
                ("allow_input_capture", "Works during input capture"),
            ]
            flag_checks = {}
            current_flags = initial.get("flags", {}) or {}
            for index, (name, label_text) in enumerate(flag_names):
                check = Gtk.CheckButton.new_with_label(label_text)
                check.set_active(bool(current_flags.get(name, False)))
                flags_grid.attach(check, index % 2, index // 2, 1, 1)
                flag_checks[name] = check
            body.pack_start(flags_frame, False, False, 4)

            device_filter = current_flags.get("device", {}) or {}
            device_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            device_label = Gtk.Label(label="Device names")
            device_row.pack_start(device_label, False, False, 0)
            device_entry = Gtk.Entry()
            device_entry.set_placeholder_text("Leave empty to allow every device")
            device_entry.set_text(", ".join(device_filter.get("list", [])))
            device_row.pack_start(device_entry, True, True, 0)
            device_inclusive = Gtk.CheckButton.new_with_label("Inclusive device list")
            device_inclusive.set_active(bool(device_filter.get("inclusive", True)))
            body.pack_start(device_row, False, False, 0)
            body.pack_start(device_inclusive, False, False, 0)

            description_label = Gtk.Label(label="Description")
            description_label.set_xalign(0)
            body.pack_start(description_label, False, False, 0)
            description_view = Gtk.TextView()
            description_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
            description_view.set_size_request(-1, 72)
            description_buffer = description_view.get_buffer()
            description_buffer.set_text(str(initial.get("description", "")))
            description_scroll = Gtk.ScrolledWindow()
            description_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
            description_scroll.set_min_content_height(76)
            description_scroll.add(description_view)
            body.pack_start(description_scroll, False, False, 0)

            advanced = Gtk.Expander(label="Advanced Lua expression")
            advanced_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            advanced_hint = Gtk.Label(
                label="Optional. A non-empty expression replaces the dispatcher and arguments. Use only trusted Lua code; it runs when Hyprland loads this configuration. Local variables from the original config are not in scope here, so use globals or self-contained code."
            )
            advanced_hint.set_xalign(0)
            advanced_hint.set_line_wrap(True)
            advanced_box.pack_start(advanced_hint, False, False, 0)
            lua_view = Gtk.TextView()
            lua_view.set_monospace(True)
            lua_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
            lua_view.set_size_request(-1, 120)
            lua_buffer = lua_view.get_buffer()
            lua_buffer.set_text(str(initial.get("lua_expression", "")))
            lua_scroll = Gtk.ScrolledWindow()
            lua_scroll.set_min_content_height(124)
            lua_scroll.add(lua_view)
            advanced_box.pack_start(lua_scroll, False, False, 0)
            advanced.add(advanced_box)
            body.pack_start(advanced, False, False, 4)

            if item and item.get("source_file"):
                source_label = Gtk.Label(
                    label=f"Read from {item.get('source_file')}:{item.get('source_line', 0)}"
                )
                source_label.set_xalign(0)
                source_label.set_selectable(True)
                source_label.set_line_wrap(True)
                body.pack_start(source_label, False, False, 0)
            if item and not item.get("source_resolved", True) and not item.get("managed"):
                warning = Gtk.Label(
                    label="The original Lua expression could not be matched automatically. Enter the intended command or Lua expression before saving the override."
                )
                warning.set_xalign(0)
                warning.set_line_wrap(True)
                body.pack_start(warning, False, False, 0)

            dialog.show_all()
            if dialog.run() == Gtk.ResponseType.OK:
                values = {key: widget.get_text() for key, widget in fields.items()}
                start, end = description_buffer.get_bounds()
                values["description"] = description_buffer.get_text(start, end, True)
                start, end = lua_buffer.get_bounds()
                values["lua_expression"] = lua_buffer.get_text(start, end, True).strip()
                values["flags"] = {
                    name: check.get_active() for name, check in flag_checks.items()
                }
                device_names = [name.strip() for name in device_entry.get_text().split(",") if name.strip()]
                if device_names:
                    values["flags"]["device"] = {
                        "inclusive": device_inclusive.get_active(),
                        "list": device_names,
                    }
                values["action_kind"] = "lua" if values["lua_expression"] else (
                    "command" if values["dispatcher"] in ("exec", "exec_cmd", "execr", "exec_raw")
                    else "dispatcher"
                )
                try:
                    if item and item.get("managed"):
                        allow_conflict = item["key"] != values["key"]
                        if allow_conflict and not self.confirm_override():
                            dialog.destroy()
                            return
                        update_keybind(item["id"], values, allow_conflict=allow_conflict)
                    elif item:
                        values["source_submap"] = item.get("submap", "")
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
            if item.get("source_backup"):
                dialog.format_secondary_text(
                    "This shortcut was migrated from a source-owned submap. Restoring it will put its original action, key, flags and description back into the managed submap."
                )
                action_label = "Restore original"
            else:
                dialog.format_secondary_text(
                    "Only the selected HyprDesk-managed shortcut will be removed. If it overrides a global source shortcut, the original binding returns on reload."
                )
                action_label = "Delete"
            dialog.add_button(action_label, Gtk.ResponseType.OK)
            if dialog.run() == Gtk.ResponseType.OK:
                try:
                    restored = delete_keybind(item["id"])
                    if restored:
                        self.status.set_text("Original source action restored in the managed submap.")
                    else:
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
