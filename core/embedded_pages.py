from __future__ import annotations

from module_manager import ModuleError
from visual_keybinds import (
    add_keybind, delete_keybind, list_keybinds, update_keybind,
    integration_installed, describe_binding,
)
from window_workspace import (
    adjust_split_ratio, close_window, create_workspace, current_layout,
    focus_monitor, focus_window, focus_workspace, list_monitors, list_windows, list_workspaces,
    minimize_window, restore_all_minimized, restore_window, set_layout,
    move_window, move_workspace_to_monitor, rename_workspace,
    toggle_floating, toggle_fullscreen, toggle_pin,
)
from desktop_utilities import clipboard_clear, clipboard_copy, clipboard_read, take_screenshot
from diagnostics import collect_diagnostics


def create_keybind_page(Gtk, Gdk, GLib):
    class KeybindPage(Gtk.Box):
        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            self.set_border_width(12)
            self.rows = []

            outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            self.view_stack = Gtk.Stack()
            self.view_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
            self.pack_start(self.view_stack, True, True, 0)
            self.view_stack.add_named(outer, "list")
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
            outer.pack_start(actions, False, False, 0)
            self.tree.get_selection().connect("changed", self.selection_changed)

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
            editor_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            editor_page.set_border_width(12)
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

            heading = Gtk.Label(label="Edit shortcut" if item else "Add shortcut")
            heading.set_xalign(0)
            heading.get_style_context().add_class("hd-section")
            editor_page.pack_start(heading, False, False, 0)

            scroller = Gtk.ScrolledWindow()
            scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            body.set_border_width(4)
            scroller.add(body)
            editor_page.pack_start(scroller, True, True, 0)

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

            actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            cancel = Gtk.Button(label="Back to shortcuts")
            cancel.connect("clicked", lambda *_: self.view_stack.set_visible_child_name("list"))
            save = Gtk.Button(label="Save shortcut")
            save.get_style_context().add_class("suggested-action")
            save.connect(
                "clicked", self.save_editor, item, fields, description_buffer,
                lua_buffer, flag_checks, device_entry, device_inclusive,
            )
            actions.pack_end(save, False, False, 0)
            actions.pack_start(cancel, False, False, 0)
            editor_page.pack_start(actions, False, False, 0)

            existing = self.view_stack.get_child_by_name("editor")
            if existing is not None:
                self.view_stack.remove(existing)
            self.view_stack.add_named(editor_page, "editor")
            self.view_stack.set_visible_child_name("editor")
            self.show_all()

        def save_editor(
            self, _button, item, fields, description_buffer, lua_buffer,
            flag_checks, device_entry, device_inclusive,
        ):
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
                        return
                    update_keybind(item["id"], values, allow_conflict=allow_conflict)
                elif item:
                    values["source_submap"] = item.get("submap", "")
                    if not self.confirm_override():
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
                self.view_stack.set_visible_child_name("list")
            except (ModuleError, ValueError) as error:
                self.show_error("Could not save shortcut", error)

        def capture_shortcut(self, _button, target):
            from gi.repository import Gdk
            dialog = Gtk.Dialog(title="Capture shortcut", transient_for=self.get_toplevel(), flags=Gtk.DialogFlags.MODAL)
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
                transient_for=self.get_toplevel(), flags=Gtk.DialogFlags.MODAL,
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
                transient_for=self.get_toplevel(), flags=Gtk.DialogFlags.MODAL,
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
                transient_for=self.get_toplevel(), flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.ERROR,
                buttons=Gtk.ButtonsType.CLOSE, text=title_text,
            )
            dialog.format_secondary_text(str(error))
            dialog.run()
            dialog.destroy()

    return KeybindPage()


def create_window_page(Gtk, Gdk, GLib):
    class WindowWorkspacePage(Gtk.Box):
        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.set_border_width(12)
            self.windows: list[dict] = []
            self.workspaces: list[dict] = []
            self.monitors: list[dict] = []

            root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.pack_start(root, True, True, 0)
            toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            refresh = Gtk.Button(label="Refresh")
            refresh.connect("clicked", lambda *_: self.refresh())
            toolbar.pack_start(refresh, False, False, 0)
            root.pack_start(toolbar, False, False, 0)

            self.notebook = Gtk.Notebook()
            root.pack_start(self.notebook, True, True, 0)

            overview_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            overview_page.set_border_width(12)
            overview_heading = Gtk.Label(label="Workspace overview")
            overview_heading.set_xalign(0)
            overview_page.pack_start(overview_heading, False, False, 0)
            self.overview_flow = Gtk.FlowBox()
            self.overview_flow.set_selection_mode(Gtk.SelectionMode.NONE)
            self.overview_flow.set_min_children_per_line(1)
            self.overview_flow.set_max_children_per_line(4)
            self.overview_flow.set_row_spacing(8)
            self.overview_flow.set_column_spacing(8)
            self.overview_flow.set_homogeneous(True)
            overview_scroll = Gtk.ScrolledWindow()
            overview_scroll.add(self.overview_flow)
            overview_page.pack_start(overview_scroll, True, True, 0)
            self.notebook.append_page(overview_page, Gtk.Label(label="Overview"))

            self.window_store = Gtk.ListStore(str, str, str, str, str, str, str)
            self.window_tree = Gtk.TreeView(model=self.window_store)
            for title, index, width in (
                ("Window", 0, 260), ("Application", 1, 180), ("Workspace", 2, 110),
                ("Monitor", 3, 100), ("State", 4, 150), ("Address", 5, 150),
            ):
                renderer = Gtk.CellRendererText()
                column = Gtk.TreeViewColumn(title, renderer, text=index)
                column.set_resizable(True)
                column.set_min_width(width)
                self.window_tree.append_column(column)
            self.window_tree.get_selection().set_mode(Gtk.SelectionMode.SINGLE)
            self.window_tree.connect("row-activated", lambda *_: self.focus_selected_window())
            window_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            window_scroll = Gtk.ScrolledWindow()
            window_scroll.add(self.window_tree)
            window_page.pack_start(window_scroll, True, True, 0)
            window_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            for label, callback in (
                ("Focus", self.focus_selected_window),
                ("Move to workspace", self.move_selected_window),
                ("Float / Tile", self.float_selected_window),
                ("Maximize", self.fullscreen_selected_window),
                ("Pin", self.pin_selected_window),
                ("Minimize", self.minimize_selected_window),
                ("Restore", self.restore_selected_window),
                ("Restore all", self.restore_all_windows),
                ("Close window", self.close_selected_window),
            ):
                button = Gtk.Button(label=label)
                button.connect("clicked", lambda _button, fn=callback: fn())
                window_actions.pack_start(button, False, False, 0)
            window_page.pack_start(window_actions, False, False, 0)
            self.notebook.append_page(window_page, Gtk.Label(label="Windows"))

            self.workspace_store = Gtk.ListStore(str, str, str, str, str)
            self.workspace_tree = Gtk.TreeView(model=self.workspace_store)
            for title, index, width in (
                ("Workspace", 0, 180), ("Monitor", 1, 140), ("Windows", 2, 90),
                ("Last active window", 3, 300),
            ):
                renderer = Gtk.CellRendererText()
                column = Gtk.TreeViewColumn(title, renderer, text=index)
                column.set_resizable(True)
                column.set_min_width(width)
                self.workspace_tree.append_column(column)
            self.workspace_tree.get_selection().set_mode(Gtk.SelectionMode.SINGLE)
            self.workspace_tree.connect("row-activated", lambda *_: self.focus_selected_workspace())
            workspace_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            workspace_scroll = Gtk.ScrolledWindow()
            workspace_scroll.add(self.workspace_tree)
            workspace_page.pack_start(workspace_scroll, True, True, 0)
            workspace_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            for label, callback in (
                ("Focus", self.focus_selected_workspace),
                ("Create", self.create_workspace_dialog),
                ("Rename", self.rename_selected_workspace),
                ("Move to monitor", self.move_selected_workspace),
            ):
                button = Gtk.Button(label=label)
                button.connect("clicked", lambda _button, fn=callback: fn())
                workspace_actions.pack_start(button, False, False, 0)
            workspace_page.pack_start(workspace_actions, False, False, 0)
            self.notebook.append_page(workspace_page, Gtk.Label(label="Workspaces"))

            layout_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            layout_page.set_border_width(18)
            self.layout_status = Gtk.Label(label="Current layout: unknown")
            self.layout_status.set_xalign(0)
            layout_page.pack_start(self.layout_status, False, False, 0)
            layout_buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            for name in ("dwindle", "master", "scrolling"):
                button = Gtk.Button(label=name.title())
                button.connect("clicked", lambda _button, value=name: self.run_action(
                    lambda: set_layout(value)
                ))
                layout_buttons.pack_start(button, False, False, 0)
            layout_page.pack_start(layout_buttons, False, False, 0)
            layout_page.pack_start(Gtk.Label(
                label="These layout changes apply at runtime. They do not rewrite your Hyprland configuration."
            ), False, False, 0)
            split_buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            for label, delta in (("Narrow split", -0.05), ("Widen split", 0.05)):
                button = Gtk.Button(label=label)
                button.connect("clicked", lambda _button, value=delta: self.run_action(
                    lambda: adjust_split_ratio(value)
                ))
                split_buttons.pack_start(button, False, False, 0)
            layout_page.pack_start(split_buttons, False, False, 0)
            self.notebook.append_page(layout_page, Gtk.Label(label="Layout"))

            display_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            display_page.set_border_width(12)
            display_intro = Gtk.Label(label="Connected displays · live data from Hyprland")
            display_intro.set_xalign(0)
            display_page.pack_start(display_intro, False, False, 0)
            self.monitor_store = Gtk.ListStore(str, str, str, str, str, str, str)
            self.monitor_tree = Gtk.TreeView(model=self.monitor_store)
            for title, index, width in (
                ("Output", 0, 120), ("Display", 1, 220), ("Resolution", 2, 150),
                ("Refresh", 3, 100), ("Scale", 4, 80), ("Position", 5, 110),
                ("State", 6, 100),
            ):
                renderer = Gtk.CellRendererText()
                column = Gtk.TreeViewColumn(title, renderer, text=index)
                column.set_resizable(True)
                column.set_min_width(width)
                self.monitor_tree.append_column(column)
            self.monitor_tree.get_selection().set_mode(Gtk.SelectionMode.SINGLE)
            self.monitor_tree.connect("row-activated", lambda *_: self.focus_selected_monitor())
            display_scroll = Gtk.ScrolledWindow()
            display_scroll.add(self.monitor_tree)
            display_page.pack_start(display_scroll, True, True, 0)
            display_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            focus_monitor_button = Gtk.Button(label="Focus selected monitor")
            focus_monitor_button.connect("clicked", lambda *_: self.focus_selected_monitor())
            display_actions.pack_start(focus_monitor_button, False, False, 0)
            display_page.pack_start(display_actions, False, False, 0)
            self.monitor_details = Gtk.Label(label="Select a display to inspect available modes and details.")
            self.monitor_details.set_xalign(0)
            self.monitor_details.set_line_wrap(True)
            display_page.pack_start(self.monitor_details, False, False, 0)
            self.monitor_tree.get_selection().connect("changed", self.on_monitor_selected)
            self.notebook.append_page(display_page, Gtk.Label(label="Displays"))

            footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.status = Gtk.Label(label="Live data is read from Hyprland when refreshed.")
            self.status.set_xalign(0)
            footer.pack_start(self.status, True, True, 0)
            root.pack_start(footer, False, False, 0)

        def show_error(self, error):
            dialog = Gtk.MessageDialog(
                transient_for=self.get_toplevel(), flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.CLOSE,
                text="Hyprland operation failed",
            )
            dialog.format_secondary_text(str(error))
            dialog.run()
            dialog.destroy()

        def run_action(self, action):
            try:
                action()
                self.status.set_text("Action sent to Hyprland.")
                self.refresh()
            except ModuleError as error:
                self.show_error(error)

        def refresh(self):
            try:
                self.windows = list_windows()
                self.workspaces = list_workspaces()
                self.monitors = list_monitors()
                self.monitor_store.clear()
                for monitor in self.monitors:
                    resolution = f"{monitor['width']} × {monitor['height']}" if monitor["width"] and monitor["height"] else "Unknown"
                    display_name = " ".join(part for part in (monitor["make"], monitor["model"]) if part) or monitor["description"]
                    state = "Focused" if monitor["focused"] else ("Disabled" if monitor["disabled"] else "Connected")
                    self.monitor_store.append([
                        monitor["name"], display_name, resolution,
                        f"{monitor['refresh_rate']:.2f} Hz", f"{monitor['scale']:g}×",
                        f"{monitor['x']}, {monitor['y']}", state,
                    ])
                self.window_store.clear()
                for item in self.windows:
                    state = ", ".join(name for name, enabled in (
                        ("Floating", item["floating"]), ("Maximized", item["fullscreen"]),
                        ("Pinned", item["pinned"]), ("Focused", item["focused"]),
                        ("Minimized", item["minimized"]),
                    ) if enabled) or "Tiled"
                    self.window_store.append([
                        item["title"], item["class"], str(item["workspace_name"]),
                        item["monitor"], state, item["address"], item["address"],
                    ])
                self.workspace_store.clear()
                for item in self.workspaces:
                    self.workspace_store.append([
                        str(item["name"]), item["monitor"], str(item["windows"]),
                        item["last_window"], str(item["id"]),
                    ])
                for child in self.overview_flow.get_children():
                    self.overview_flow.remove(child)
                for item in self.workspaces:
                    card = Gtk.Button()
                    card.set_relief(Gtk.ReliefStyle.NONE)
                    details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
                    name = Gtk.Label()
                    name.set_markup(f"<b>{GLib.markup_escape_text(str(item['name']))}</b>")
                    monitor = Gtk.Label(label=str(item["monitor"] or "No monitor"))
                    count = Gtk.Label(label=f"{item['windows']} window(s)")
                    details.pack_start(name, False, False, 0)
                    details.pack_start(monitor, False, False, 0)
                    details.pack_start(count, False, False, 0)
                    card.add(details)
                    card.connect("clicked", lambda _button, target=item: self.run_action(
                        lambda: focus_workspace(
                            str(target["name"]) if str(target["name"]).startswith("name:")
                            else str(target["id"])
                        )
                    ))
                    self.overview_flow.add(card)
                self.overview_flow.show_all()
                self.status.set_text(f"{len(self.windows)} windows · {len(self.workspaces)} workspaces")
                self.layout_status.set_text(f"Current layout: {current_layout()}")
            except ModuleError as error:
                self.status.set_text(str(error))

        def selected_monitor(self):
            model, iterator = self.monitor_tree.get_selection().get_selected()
            if iterator is None:
                return None
            name = model.get_value(iterator, 0)
            return next((item for item in self.monitors if item["name"] == name), None)

        def on_monitor_selected(self, _selection):
            item = self.selected_monitor()
            if not item:
                return
            modes = ", ".join(item["available_modes"][:12]) or "Not reported"
            self.monitor_details.set_text(
                f"{item['name']} · {item['make']} {item['model']} · "
                f"{item['width']}×{item['height']} @ {item['refresh_rate']:.2f} Hz · "
                f"Scale {item['scale']:g} · Position {item['x']},{item['y']} · "
                f"Transform {item['transform']}\nAvailable modes: {modes}"
            )

        def focus_selected_monitor(self):
            item = self.selected_monitor()
            if item:
                self.run_action(lambda: focus_monitor(item["name"]))

        def selected_window(self):
            model, iterator = self.window_tree.get_selection().get_selected()
            if iterator is None:
                return None
            address = model.get_value(iterator, 5)
            return next((item for item in self.windows if item["address"] == address), None)

        def selected_workspace(self):
            model, iterator = self.workspace_tree.get_selection().get_selected()
            if iterator is None:
                return None
            workspace_id = model.get_value(iterator, 4)
            return next((item for item in self.workspaces if str(item["id"]) == workspace_id), None)

        def focus_selected_window(self):
            item = self.selected_window()
            if item:
                self.run_action(lambda: focus_window(item["address"]))

        def close_selected_window(self):
            item = self.selected_window()
            if not item:
                return
            dialog = Gtk.MessageDialog(
                transient_for=self.get_toplevel(), flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.NONE,
                text="Close selected window?",
            )
            dialog.format_secondary_text(f"{item['title']} will receive a normal close request.")
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.add_button("Close window", Gtk.ResponseType.OK)
            response = dialog.run()
            dialog.destroy()
            if response == Gtk.ResponseType.OK:
                self.run_action(lambda: close_window(item["address"]))

        def move_selected_window(self):
            item = self.selected_window()
            if not item:
                return
            dialog = Gtk.Dialog(title="Move window", transient_for=self.get_toplevel(), flags=Gtk.DialogFlags.MODAL)
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.add_button("Move", Gtk.ResponseType.OK)
            entry = Gtk.Entry()
            entry.set_placeholder_text("Workspace ID or name:Workspace")
            entry.set_text(str(item["workspace_name"]))
            dialog.get_content_area().pack_start(entry, True, True, 12)
            dialog.show_all()
            response = dialog.run()
            value = entry.get_text()
            dialog.destroy()
            if response == Gtk.ResponseType.OK:
                self.run_action(lambda: move_window(item["address"], value))

        def float_selected_window(self):
            item = self.selected_window()
            if item:
                self.run_action(lambda: toggle_floating(item["address"]))

        def fullscreen_selected_window(self):
            item = self.selected_window()
            if item:
                self.run_action(lambda: toggle_fullscreen(item["address"]))

        def pin_selected_window(self):
            item = self.selected_window()
            if item:
                self.run_action(lambda: toggle_pin(item["address"]))

        def minimize_selected_window(self):
            item = self.selected_window()
            if item:
                self.run_action(lambda: minimize_window(item["address"]))

        def restore_selected_window(self):
            item = self.selected_window()
            if item:
                self.run_action(lambda: restore_window(item["address"]))

        def restore_all_windows(self):
            self.run_action(restore_all_minimized)

        def focus_selected_workspace(self):
            item = self.selected_workspace()
            if item:
                target = item["name"] if str(item["name"]).startswith("name:") else str(item["id"])
                self.run_action(lambda: focus_workspace(target))

        def create_workspace_dialog(self):
            dialog = Gtk.Dialog(title="Create workspace", transient_for=self.get_toplevel(), flags=Gtk.DialogFlags.MODAL)
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.add_button("Create", Gtk.ResponseType.OK)
            entry = Gtk.Entry()
            entry.set_placeholder_text("Workspace name or ID")
            dialog.get_content_area().pack_start(entry, True, True, 12)
            dialog.show_all()
            response = dialog.run()
            value = entry.get_text()
            dialog.destroy()
            if response == Gtk.ResponseType.OK:
                self.run_action(lambda: create_workspace(value))

        def rename_selected_workspace(self):
            item = self.selected_workspace()
            if not item:
                return
            if not isinstance(item["id"], int) or item["id"] < 0:
                self.show_error("Only regular workspaces with a numeric ID can be renamed.")
                return
            dialog = Gtk.Dialog(title="Rename workspace", transient_for=self.get_toplevel(), flags=Gtk.DialogFlags.MODAL)
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.add_button("Rename", Gtk.ResponseType.OK)
            entry = Gtk.Entry()
            entry.set_text(item["name"])
            dialog.get_content_area().pack_start(entry, True, True, 12)
            dialog.show_all()
            response = dialog.run()
            value = entry.get_text()
            dialog.destroy()
            if response == Gtk.ResponseType.OK:
                self.run_action(lambda: rename_workspace(item["id"], value))

        def move_selected_workspace(self):
            item = self.selected_workspace()
            if not item:
                return
            try:
                monitors = list_monitors()
            except ModuleError as error:
                self.show_error(error)
                return
            dialog = Gtk.Dialog(title="Move workspace to monitor", transient_for=self.get_toplevel(), flags=Gtk.DialogFlags.MODAL)
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.add_button("Move", Gtk.ResponseType.OK)
            combo = Gtk.ComboBoxText()
            for monitor in monitors:
                combo.append_text(monitor["name"])
            if monitors:
                combo.set_active(0)
            dialog.get_content_area().pack_start(combo, True, True, 12)
            dialog.show_all()
            response = dialog.run()
            monitor = combo.get_active_text()
            dialog.destroy()
            if response == Gtk.ResponseType.OK and monitor:
                self.run_action(lambda: move_workspace_to_monitor(str(item["id"]), monitor))

    return WindowWorkspacePage()


def create_utilities_page(Gtk, Gdk, GLib):
    class UtilitiesPage(Gtk.Box):
        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            self.set_border_width(14)

            root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            self.pack_start(root, True, True, 0)
            header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            heading = Gtk.Label()
            heading.set_markup("<b>Desktop Utilities</b>")
            heading.set_xalign(0)
            header.pack_start(heading, True, True, 0)
            root.pack_start(header, False, False, 0)
            clipboard_title = Gtk.Label()
            clipboard_title.set_markup("<b>Clipboard text</b>")
            clipboard_title.set_xalign(0)
            root.pack_start(clipboard_title, False, False, 0)

            self.clipboard = Gtk.TextView()
            self.clipboard.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
            self.clipboard.get_buffer().set_text("")
            scroll = Gtk.ScrolledWindow()
            scroll.set_min_content_height(240)
            scroll.add(self.clipboard)
            root.pack_start(scroll, True, True, 0)

            clipboard_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            for label, callback in (
                ("Read clipboard", self.read_clipboard),
                ("Copy editor text", self.copy_editor),
                ("Clear clipboard", self.clear_clipboard),
            ):
                button = Gtk.Button(label=label)
                button.connect("clicked", lambda _button, fn=callback: fn())
                clipboard_actions.pack_start(button, False, False, 0)
            root.pack_start(clipboard_actions, False, False, 0)

            separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
            root.pack_start(separator, False, False, 0)
            screenshot_title = Gtk.Label()
            screenshot_title.set_markup("<b>Screenshots</b>")
            screenshot_title.set_xalign(0)
            root.pack_start(screenshot_title, False, False, 0)
            screenshot_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            full = Gtk.Button(label="Capture full screen")
            full.connect("clicked", lambda *_: self.capture(False))
            region = Gtk.Button(label="Select region")
            region.connect("clicked", lambda *_: self.capture(True))
            screenshot_actions.pack_start(full, False, False, 0)
            screenshot_actions.pack_start(region, False, False, 0)
            root.pack_start(screenshot_actions, False, False, 0)

            footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.status = Gtk.Label(label="Clipboard access is on demand. Screenshots are saved to Pictures/Screenshots.")
            self.status.set_xalign(0)
            footer.pack_start(self.status, True, True, 0)
            root.pack_start(footer, False, False, 0)

        def show_error(self, error):
            dialog = Gtk.MessageDialog(
                transient_for=self.get_toplevel(), flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.CLOSE,
                text="Desktop utility failed",
            )
            dialog.format_secondary_text(str(error))
            dialog.run()
            dialog.destroy()

        def read_clipboard(self):
            try:
                self.clipboard.get_buffer().set_text(clipboard_read())
                self.status.set_text("Clipboard text loaded.")
            except ModuleError as error:
                self.status.set_text(str(error))

        def copy_editor(self):
            buffer = self.clipboard.get_buffer()
            start, end = buffer.get_bounds()
            try:
                clipboard_copy(buffer.get_text(start, end, True))
                self.status.set_text("Text copied to the Wayland clipboard.")
            except ModuleError as error:
                self.show_error(error)

        def clear_clipboard(self):
            try:
                clipboard_clear()
                self.clipboard.get_buffer().set_text("")
                self.status.set_text("Clipboard cleared.")
            except ModuleError as error:
                self.show_error(error)

        def capture(self, region):
            try:
                path = take_screenshot(region)
                self.status.set_text(f"Screenshot saved: {path}")
            except ModuleError as error:
                self.show_error(error)

    return UtilitiesPage()



def create_diagnostics_page(Gtk, Gdk, GLib):
    class DiagnosticsPage(Gtk.Box):
        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.set_border_width(12)
            toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            refresh = Gtk.Button(label="Refresh report")
            refresh.connect("clicked", lambda *_: self.refresh())
            copy = Gtk.Button(label="Copy report")
            copy.connect("clicked", lambda *_: self.copy_report())
            toolbar.pack_start(refresh, False, False, 0)
            toolbar.pack_start(copy, False, False, 0)
            self.pack_start(toolbar, False, False, 0)
            self.status = Gtk.Label(label="Diagnostics are collected only when requested.")
            self.status.set_xalign(0)
            self.pack_start(self.status, False, False, 0)
            self.report = Gtk.TextView()
            self.report.set_editable(False)
            self.report.set_cursor_visible(False)
            self.report.set_monospace(True)
            self.report.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
            scroll = Gtk.ScrolledWindow()
            scroll.add(self.report)
            self.pack_start(scroll, True, True, 0)

        def refresh(self):
            try:
                content = collect_diagnostics()
                self.report.get_buffer().set_text(content)
                self.status.set_text("Report refreshed. Review it before sharing.")
            except ModuleError as error:
                self.status.set_text(str(error))

        def copy_report(self):
            start, end = self.report.get_buffer().get_bounds()
            content = self.report.get_buffer().get_text(start, end, True)
            if not content:
                self.status.set_text("Refresh the report before copying.")
                return
            clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            clipboard.set_text(content, -1)
            clipboard.store()
            self.status.set_text("Diagnostic report copied to clipboard.")

    return DiagnosticsPage()


def create_hyprland_config_page(Gtk, Gdk, GLib):
    from hyprland_config import (
        config_errors, list_backups, read_config, reload_config,
        restore_backup, save_config,
    )

    class HyprlandConfigPage(Gtk.Box):
        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.set_border_width(12)
            toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.reload_button = Gtk.Button(label="Reload Hyprland")
            self.reload_button.connect("clicked", lambda *_: self.reload())
            self.check_button = Gtk.Button(label="Check configuration")
            self.check_button.connect("clicked", lambda *_: self.check())
            self.backup_combo = Gtk.ComboBoxText()
            self.refresh_backups()
            restore = Gtk.Button(label="Restore backup")
            restore.connect("clicked", lambda *_: self.restore())
            toolbar.pack_start(self.reload_button, False, False, 0)
            toolbar.pack_start(self.check_button, False, False, 0)
            toolbar.pack_start(self.backup_combo, True, True, 0)
            toolbar.pack_start(restore, False, False, 0)
            self.pack_start(toolbar, False, False, 0)

            self.status = Gtk.Label(label="Edit the active Hyprland configuration. Every save creates a backup and rolls back if reload fails.")
            self.status.set_xalign(0)
            self.status.set_line_wrap(True)
            self.pack_start(self.status, False, False, 0)

            self.editor = Gtk.TextView()
            self.editor.set_monospace(True)
            self.editor.set_wrap_mode(Gtk.WrapMode.NONE)
            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
            scroll.add(self.editor)
            self.pack_start(scroll, True, True, 0)

            actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            load = Gtk.Button(label="Discard edits / Reload file")
            load.connect("clicked", lambda *_: self.load())
            save = Gtk.Button(label="Save, backup & apply")
            save.get_style_context().add_class("suggested-action")
            save.connect("clicked", lambda *_: self.save())
            actions.pack_start(load, False, False, 0)
            actions.pack_end(save, False, False, 0)
            self.pack_start(actions, False, False, 0)
            self.load()

        def set_status(self, message, error=False):
            self.status.set_text(message)
            context = self.status.get_style_context()
            context.remove_class("hd-error")
            if error:
                context.add_class("hd-error")

        def load(self):
            try:
                self.editor.get_buffer().set_text(read_config())
                self.set_status("Loaded ~/.config/hypr/hyprland.lua")
                self.refresh_backups()
            except ModuleError as error:
                self.set_status(str(error), True)

        def refresh_backups(self):
            if not hasattr(self, "backup_combo"):
                return
            self.backup_combo.remove_all()
            for path in list_backups():
                self.backup_combo.append(path.name, path.name)
            self.backup_combo.set_active(0)

        def current_text(self):
            start, end = self.editor.get_buffer().get_bounds()
            return self.editor.get_buffer().get_text(start, end, True)

        def save(self):
            dialog = Gtk.MessageDialog(
                transient_for=self.get_toplevel(), flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.CANCEL,
                text="Apply Hyprland configuration changes?",
            )
            dialog.add_button("Save, backup & apply", Gtk.ResponseType.ACCEPT)
            dialog.format_secondary_text(
                "HyprDesk first backs up the current file, then reloads Hyprland. "
                "If reload or validation fails, it attempts to restore the original file automatically."
            )
            response = dialog.run()
            dialog.destroy()
            if response != Gtk.ResponseType.ACCEPT:
                return
            try:
                backup = save_config(self.current_text())
                self.set_status(f"Configuration applied successfully. Backup: {backup.name}")
                self.refresh_backups()
            except ModuleError as error:
                self.set_status(str(error), True)

        def check(self):
            try:
                errors = config_errors()
                self.set_status(errors or "Hyprland reports no configuration errors.")
            except ModuleError as error:
                self.set_status(str(error), True)

        def reload(self):
            try:
                reload_config()
                errors = config_errors()
                self.set_status(errors or "Hyprland configuration reloaded.")
            except ModuleError as error:
                self.set_status(str(error), True)

        def restore(self):
            name = self.backup_combo.get_active_id()
            if not name:
                self.set_status("No backup is available.", True)
                return
            from hyprland_config import BACKUP_DIR
            try:
                safety_copy = restore_backup(str(BACKUP_DIR / name))
                self.load()
                self.set_status(f"Backup restored and applied. Previous config saved as {safety_copy.name}")
                self.refresh_backups()
            except ModuleError as error:
                self.set_status(str(error), True)

    return HyprlandConfigPage()

def create_hyprland_controls_page(Gtk, Gdk, GLib):
    from hyprland_controls import get_settings, save_settings

    class HyprlandControlsPage(Gtk.Box):
        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.set_border_width(12)
            self.controls = {}

            heading = Gtk.Label(label="Hyprland layout and effects")
            heading.set_xalign(0)
            heading.get_style_context().add_class("hd-section")
            self.pack_start(heading, False, False, 0)
            intro = Gtk.Label(
                label="These controls change Hyprland itself. Values are written to a clearly marked HyprDesk block in hyprland.lua; the original file is backed up and automatically restored if validation fails."
            )
            intro.set_xalign(0)
            intro.set_line_wrap(True)
            intro.get_style_context().add_class("hd-muted")
            self.pack_start(intro, False, False, 0)

            grid = Gtk.Grid()
            grid.set_column_spacing(18)
            grid.set_row_spacing(12)
            grid.set_hexpand(True)
            fields = (
                ("general.gaps_in", "Inner gaps", 0, 100, 1, 0),
                ("general.gaps_out", "Outer gaps", 0, 100, 1, 0),
                ("general.border_size", "Border size", 0, 20, 1, 0),
                ("decoration.rounding", "Corner radius", 0, 100, 1, 0),
                ("decoration.active_opacity", "Active window opacity", 0, 1, 0.01, 2),
                ("decoration.inactive_opacity", "Inactive window opacity", 0, 1, 0.01, 2),
            )
            for index, (key, label_text, lower, upper, step, digits) in enumerate(fields):
                label = Gtk.Label(label=label_text)
                label.set_xalign(0)
                adjustment = Gtk.Adjustment(
                    value=0, lower=lower, upper=upper,
                    step_increment=step, page_increment=step * 5,
                )
                control = Gtk.SpinButton(adjustment=adjustment, climb_rate=step, digits=digits)
                control.set_numeric(True)
                control.set_hexpand(False)
                self.controls[key] = control
                row = index // 2
                column = (index % 2) * 2
                grid.attach(label, column, row, 1, 1)
                grid.attach(control, column + 1, row, 1, 1)

            self.blur = Gtk.CheckButton(label="Enable window background blur")
            self.animations = Gtk.CheckButton(label="Enable Hyprland animations")
            self.controls["decoration.blur.enabled"] = self.blur
            self.controls["animations.enabled"] = self.animations
            grid.attach(self.blur, 0, 3, 2, 1)
            grid.attach(self.animations, 2, 3, 2, 1)

            behavior_frame = Gtk.Frame(label="Window interaction and snapping")
            behavior_grid = Gtk.Grid(column_spacing=18, row_spacing=10)
            behavior_grid.set_border_width(12)
            behavior_checks = (
                ("general.resize_on_border", "Resize by dragging window borders"),
                ("general.snap.enabled", "Enable snapping for floating windows"),
                ("general.snap.respect_gaps", "Respect inner window gaps"),
                ("general.snap.border_overlap", "Allow borders to overlap while snapping"),
            )
            for index, (key, label_text) in enumerate(behavior_checks):
                control = Gtk.CheckButton(label=label_text)
                self.controls[key] = control
                behavior_grid.attach(control, (index % 2) * 2, index // 2, 2, 1)
            behavior_fields = (
                ("general.extend_border_grab_area", "Border resize grab area", 0, 100),
                ("general.snap.monitor_gap", "Monitor snap distance", 0, 100),
                ("general.snap.window_gap", "Window snap distance", 0, 100),
            )
            for index, (key, label_text, lower, upper) in enumerate(behavior_fields):
                label = Gtk.Label(label=label_text)
                label.set_xalign(0)
                adjustment = Gtk.Adjustment(
                    value=0, lower=lower, upper=upper,
                    step_increment=1, page_increment=5,
                )
                control = Gtk.SpinButton(adjustment=adjustment, climb_rate=1, digits=0)
                self.controls[key] = control
                behavior_grid.attach(label, 0, 2 + index, 1, 1)
                behavior_grid.attach(control, 1, 2 + index, 1, 1)
            behavior_frame.add(behavior_grid)
            grid.attach(behavior_frame, 0, 4, 4, 1)

            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scroll.add(grid)
            self.pack_start(scroll, True, True, 0)

            footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.status = Gtk.Label(label="Loading current Hyprland values…")
            self.status.set_xalign(0)
            self.status.set_line_wrap(True)
            footer.pack_start(self.status, True, True, 0)
            refresh = Gtk.Button(label="Refresh")
            refresh.connect("clicked", lambda *_: self.refresh())
            apply_button = Gtk.Button(label="Save, backup & apply")
            apply_button.get_style_context().add_class("suggested-action")
            apply_button.connect("clicked", lambda *_: self.apply())
            footer.pack_end(apply_button, False, False, 0)
            footer.pack_end(refresh, False, False, 0)
            self.pack_start(footer, False, False, 0)
            self.refresh()

        def refresh(self):
            try:
                values = get_settings()
                for key, control in self.controls.items():
                    value = values[key]
                    if isinstance(control, Gtk.CheckButton):
                        control.set_active(bool(value))
                    else:
                        control.set_value(float(value))
                self.status.set_text("Current values loaded from the running Hyprland session.")
            except ModuleError as error:
                self.status.set_text(str(error))

        def apply(self):
            values = {}
            for key, control in self.controls.items():
                values[key] = control.get_active() if isinstance(control, Gtk.CheckButton) else control.get_value()
            try:
                backup = save_settings(values)
                self.status.set_text(f"Hyprland appearance settings saved and applied. Backup: {backup}")
            except ModuleError as error:
                self.status.set_text(str(error))

    return HyprlandControlsPage()

def create_hyprland_input_page(Gtk, Gdk, GLib):
    from hyprland_controls import get_settings, list_input_devices, save_settings

    class HyprlandInputPage(Gtk.Box):
        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.set_border_width(12)
            self.controls = {}

            title = Gtk.Label(label="Keyboard, mouse and touchpad")
            title.set_xalign(0)
            title.get_style_context().add_class("hd-section")
            self.pack_start(title, False, False, 0)
            note = Gtk.Label(
                label="Manage pointer sensitivity, focus behavior, key repeat and touchpad behavior. Your keyboard layout (including us,ir) and XKB switching options are deliberately left untouched."
            )
            note.set_xalign(0)
            note.set_line_wrap(True)
            note.get_style_context().add_class("hd-muted")
            self.pack_start(note, False, False, 0)

            devices_frame = Gtk.Frame(label="Connected input devices")
            self.device_list = Gtk.ListBox()
            self.device_list.set_selection_mode(Gtk.SelectionMode.NONE)
            devices_scroll = Gtk.ScrolledWindow()
            devices_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            devices_scroll.set_min_content_height(72)
            devices_scroll.set_max_content_height(120)
            devices_scroll.add(self.device_list)
            devices_frame.add(devices_scroll)
            self.pack_start(devices_frame, False, False, 0)

            grid = Gtk.Grid(column_spacing=18, row_spacing=12)
            specs = (
                ("input.sensitivity", "Pointer sensitivity", -1, 1, 0.05, 2),
                ("input.repeat_rate", "Key repeat rate", 0, 200, 1, 0),
                ("input.repeat_delay", "Key repeat delay (ms)", 0, 2000, 10, 0),
            )
            for index, (key, label_text, lower, upper, step, digits) in enumerate(specs):
                label = Gtk.Label(label=label_text)
                label.set_xalign(0)
                adjustment = Gtk.Adjustment(
                    value=0, lower=lower, upper=upper,
                    step_increment=step, page_increment=step * 5,
                )
                control = Gtk.SpinButton(adjustment=adjustment, climb_rate=step, digits=digits)
                control.set_numeric(True)
                self.controls[key] = control
                row = index // 2
                column = (index % 2) * 2
                grid.attach(label, column, row, 1, 1)
                grid.attach(control, column + 1, row, 1, 1)

            focus_label = Gtk.Label(label="Window focus behavior")
            focus_label.set_xalign(0)
            focus = Gtk.ComboBoxText()
            for option_id, option_label in (
                ("0", "Never focus on pointer movement"),
                ("1", "Focus window under pointer"),
                ("2", "Click to focus; pointer focus detached"),
                ("3", "Pointer and keyboard focus fully independent"),
            ):
                focus.append(option_id, option_label)
            self.controls["input.follow_mouse"] = focus
            grid.attach(focus_label, 0, 2, 1, 1)
            grid.attach(focus, 1, 2, 1, 1)

            accel_label = Gtk.Label(label="Pointer acceleration profile")
            accel_label.set_xalign(0)
            accel = Gtk.ComboBoxText()
            accel.append("default", "System default")
            accel.append("adaptive", "Adaptive")
            accel.append("flat", "Flat")
            accel.append("custom", "Custom (existing curve)")
            self.controls["input.accel_profile"] = accel
            grid.attach(accel_label, 2, 2, 1, 1)
            grid.attach(accel, 3, 2, 1, 1)

            self.controls["input.natural_scroll"] = Gtk.CheckButton(label="Natural scrolling (mouse)")
            self.controls["input.touchpad.natural_scroll"] = Gtk.CheckButton(label="Natural scrolling (touchpad)")
            self.controls["input.touchpad.disable_while_typing"] = Gtk.CheckButton(label="Disable touchpad while typing")
            self.controls["input.touchpad.tap_to_click"] = Gtk.CheckButton(label="Tap to click")
            grid.attach(self.controls["input.natural_scroll"], 0, 3, 2, 1)
            grid.attach(self.controls["input.touchpad.natural_scroll"], 2, 3, 2, 1)
            grid.attach(self.controls["input.touchpad.disable_while_typing"], 0, 4, 2, 1)
            grid.attach(self.controls["input.touchpad.tap_to_click"], 2, 4, 2, 1)

            gesture_heading = Gtk.Label(label="Workspace gestures")
            gesture_heading.set_xalign(0)
            gesture_heading.get_style_context().add_class("hd-section")
            grid.attach(gesture_heading, 0, 5, 4, 1)
            gesture_specs = (
                ("gestures.workspace_swipe_distance", "Swipe distance", 0, 2000, 10, 0),
                ("gestures.workspace_swipe_cancel_ratio", "Swipe cancel ratio", 0, 1, 0.05, 2),
                ("gestures.workspace_swipe_min_speed_to_force", "Minimum force speed", 0, 200, 1, 0),
            )
            for index, (key, label_text, lower, upper, step, digits) in enumerate(gesture_specs):
                label = Gtk.Label(label=label_text)
                label.set_xalign(0)
                adjustment = Gtk.Adjustment(
                    value=0, lower=lower, upper=upper,
                    step_increment=step, page_increment=step * 5,
                )
                control = Gtk.SpinButton(adjustment=adjustment, climb_rate=step, digits=digits)
                control.set_numeric(True)
                self.controls[key] = control
                row = 6 + index // 2
                column = (index % 2) * 2
                grid.attach(label, column, row, 1, 1)
                grid.attach(control, column + 1, row, 1, 1)

            gesture_flags = (
                ("gestures.workspace_swipe_invert", "Invert workspace swipe direction"),
                ("gestures.workspace_swipe_forever", "Allow swiping beyond adjacent workspaces"),
                ("gestures.workspace_swipe_create_new", "Create a workspace at the end of the swipe sequence"),
            )
            for index, (key, label_text) in enumerate(gesture_flags):
                control = Gtk.CheckButton(label=label_text)
                self.controls[key] = control
                grid.attach(control, 0, 8 + index, 4, 1)

            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scroll.add(grid)
            self.pack_start(scroll, True, True, 0)

            footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.status = Gtk.Label(label="Loading current input settings…")
            self.status.set_xalign(0)
            self.status.set_line_wrap(True)
            footer.pack_start(self.status, True, True, 0)
            refresh = Gtk.Button(label="Refresh")
            refresh.connect("clicked", lambda *_: self.refresh())
            apply_button = Gtk.Button(label="Save, backup & apply")
            apply_button.get_style_context().add_class("suggested-action")
            apply_button.connect("clicked", lambda *_: self.apply())
            footer.pack_end(apply_button, False, False, 0)
            footer.pack_end(refresh, False, False, 0)
            self.pack_start(footer, False, False, 0)
            self.refresh()

        def refresh(self):
            try:
                for child in self.device_list.get_children():
                    self.device_list.remove(child)
                devices = list_input_devices()
                if devices:
                    for device in devices:
                        details = device["type"] + (" · Default" if device["default"] else "")
                        if device["active_keymap"]:
                            details += " · " + device["active_keymap"]
                        row = Gtk.ListBoxRow()
                        line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                        line.set_border_width(6)
                        name = Gtk.Label(label=device["name"])
                        name.set_xalign(0)
                        meta = Gtk.Label(label=details)
                        meta.get_style_context().add_class("hd-muted")
                        line.pack_start(name, True, True, 0)
                        line.pack_end(meta, False, False, 0)
                        row.add(line)
                        self.device_list.add(row)
                else:
                    self.device_list.add(Gtk.Label(label="No connected input devices reported by Hyprland."))
                values = get_settings()
                for key, control in self.controls.items():
                    value = values[key]
                    if isinstance(control, Gtk.CheckButton):
                        control.set_active(bool(value))
                    elif isinstance(control, Gtk.ComboBoxText):
                        control.set_active_id(str(int(value)) if key == "input.follow_mouse" else (value or "default"))
                    else:
                        control.set_value(float(value))
                self.status.set_text("Current values loaded from Hyprland.")
            except ModuleError as error:
                self.status.set_text(str(error))

        def apply(self):
            values = {}
            for key, control in self.controls.items():
                if isinstance(control, Gtk.CheckButton):
                    values[key] = control.get_active()
                elif isinstance(control, Gtk.ComboBoxText):
                    active_id = control.get_active_id() or ""
                    values[key] = int(active_id) if key == "input.follow_mouse" else ("" if key == "input.accel_profile" and active_id == "default" else active_id)
                else:
                    values[key] = control.get_value()
            try:
                backup = save_settings(values)
                self.status.set_text(f"Input settings saved and applied. Backup: {backup}")
            except ModuleError as error:
                self.status.set_text(str(error))

    return HyprlandInputPage()


def create_window_rules_page(Gtk, Gdk, GLib):
    from window_rules import list_rules, save_rule, delete_rule

    class WindowRulesPage(Gtk.Box):
        MATCHES = (
            ("class", "Application class"),
            ("title", "Window title"),
            ("initial_class", "Initial application class"),
            ("initial_title", "Initial window title"),
            ("tag", "Window tag"),
        )
        EFFECTS = (
            ("float", "Floating"),
            ("fullscreen", "Fullscreen"),
            ("pin", "Pin to all workspaces"),
            ("center", "Center floating window"),
            ("workspace", "Open on workspace"),
            ("monitor", "Open on monitor"),
            ("size", "Floating window size"),
            ("opacity", "Window opacity"),
            ("rounding", "Corner rounding"),
            ("no_blur", "Disable blur"),
            ("no_shadow", "Disable shadow"),
            ("no_anim", "Disable animations"),
            ("no_focus", "Prevent focus"),
        )

        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.set_border_width(12)
            self.rules = []
            self.stack = Gtk.Stack()
            self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
            self.pack_start(self.stack, True, True, 0)
            self.list_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            title = Gtk.Label(label="Window Rules")
            title.set_xalign(0)
            title.get_style_context().add_class("hd-section")
            header.pack_start(title, True, True, 0)
            refresh = Gtk.Button(label="Refresh")
            refresh.connect("clicked", lambda *_: self.refresh())
            header.pack_end(refresh, False, False, 0)
            add = Gtk.Button(label="Add rule")
            add.get_style_context().add_class("suggested-action")
            add.connect("clicked", lambda *_: self.edit_rule(None))
            header.pack_end(add, False, False, 0)
            self.list_page.pack_start(header, False, False, 0)
            note = Gtk.Label(label="Create per-application behavior rules. HyprDesk writes only its own marked block in hyprland.lua, keeps a backup, reloads Hyprland and rolls back if validation fails.")
            note.set_xalign(0)
            note.set_line_wrap(True)
            note.get_style_context().add_class("hd-muted")
            self.list_page.pack_start(note, False, False, 0)
            self.rows = Gtk.ListBox()
            self.rows.set_selection_mode(Gtk.SelectionMode.NONE)
            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scroll.add(self.rows)
            self.list_page.pack_start(scroll, True, True, 0)
            self.status = Gtk.Label(label="")
            self.status.set_xalign(0)
            self.status.set_line_wrap(True)
            self.list_page.pack_start(self.status, False, False, 0)
            self.stack.add_named(self.list_page, "list")
            self.refresh()

        def refresh(self):
            try:
                self.rules = list_rules()
                for child in self.rows.get_children():
                    self.rows.remove(child)
                if not self.rules:
                    empty = Gtk.Label(label="No HyprDesk window rules yet.")
                    empty.set_xalign(0)
                    empty.set_margin_top(12)
                    self.rows.add(empty)
                for rule in self.rules:
                    row = Gtk.ListBoxRow()
                    line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                    line.set_border_width(8)
                    details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
                    name = Gtk.Label(label=rule["name"])
                    name.set_xalign(0)
                    name.get_style_context().add_class("hd-section")
                    summary = Gtk.Label(label=f'{rule["match_field"]}: {rule["match_value"]}  →  {rule["effect"]}: {rule["value"]}')
                    summary.set_xalign(0)
                    summary.set_line_wrap(True)
                    summary.get_style_context().add_class("hd-muted")
                    details.pack_start(name, False, False, 0)
                    details.pack_start(summary, False, False, 0)
                    edit = Gtk.Button(label="Edit")
                    edit.connect("clicked", lambda _button, selected=rule: self.edit_rule(selected))
                    remove = Gtk.Button(label="Delete")
                    remove.connect("clicked", self.remove_rule, rule["id"])
                    line.pack_start(details, True, True, 0)
                    line.pack_end(remove, False, False, 0)
                    line.pack_end(edit, False, False, 0)
                    row.add(line)
                    self.rows.add(row)
                self.rows.show_all()
                self.status.set_text(f"{len(self.rules)} managed rule(s). Rules are evaluated by Hyprland in their saved order.")
            except ModuleError as error:
                self.status.set_text(str(error))

        def edit_rule(self, rule):
            current = dict(rule or {})
            page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            page.set_border_width(10)
            heading = Gtk.Label(label="Edit window rule" if rule else "New window rule")
            heading.set_xalign(0)
            heading.get_style_context().add_class("hd-section")
            page.pack_start(heading, False, False, 0)
            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            body.set_border_width(4)
            scroll.add(body)
            page.pack_start(scroll, True, True, 0)

            def add_entry(label_text, value, placeholder=""):
                label = Gtk.Label(label=label_text)
                label.set_xalign(0)
                body.pack_start(label, False, False, 0)
                entry = Gtk.Entry()
                entry.set_text(str(value if value is not None else ""))
                entry.set_placeholder_text(placeholder)
                body.pack_start(entry, False, False, 0)
                return entry

            name = add_entry("Rule name", current.get("name", ""), "e.g. firefox-float")
            match_label = Gtk.Label(label="Match by")
            match_label.set_xalign(0)
            body.pack_start(match_label, False, False, 0)
            match = Gtk.ComboBoxText()
            for key, label in self.MATCHES:
                match.append(key, label)
            match.set_active_id(current.get("match_field", "class"))
            body.pack_start(match, False, False, 0)
            match_value = add_entry("Match value (regular expression)", current.get("match_value", ""), "e.g. ^firefox$")
            effect_label = Gtk.Label(label="Apply effect")
            effect_label.set_xalign(0)
            body.pack_start(effect_label, False, False, 0)
            effect = Gtk.ComboBoxText()
            for key, label in self.EFFECTS:
                effect.append(key, label)
            effect.set_active_id(current.get("effect", "float"))
            body.pack_start(effect, False, False, 0)
            value_label = Gtk.Label(label="Effect value")
            value_label.set_xalign(0)
            body.pack_start(value_label, False, False, 0)
            value_entry = add_entry("Value", current.get("value", True), "Workspace name, monitor, 900 600, opacity 0.8…")
            value_toggle = Gtk.CheckButton(label="Enabled")
            value_toggle.set_active(bool(current.get("value", True)))
            body.pack_start(value_toggle, False, False, 0)

            def update_value_widget(*_):
                kind = effect.get_active_id()
                is_bool = kind in {"float", "fullscreen", "pin", "center", "no_blur", "no_shadow", "no_anim", "no_focus"}
                value_label.set_visible(not is_bool)
                value_entry.set_visible(not is_bool)
                value_toggle.set_visible(is_bool)
                if kind == "size":
                    value_entry.set_placeholder_text("900 600")
                elif kind == "opacity":
                    value_entry.set_placeholder_text("0.1 – 1.0")
                elif kind == "workspace":
                    value_entry.set_placeholder_text("2 or name:work")
                elif kind == "monitor":
                    value_entry.set_placeholder_text("DP-1")
            effect.connect("changed", update_value_widget)
            update_value_widget()

            actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            back = Gtk.Button(label="Back")
            back.connect("clicked", lambda *_: self.stack.set_visible_child_name("list"))
            save = Gtk.Button(label="Save rule")
            save.get_style_context().add_class("suggested-action")
            def commit(*_):
                kind = effect.get_active_id()
                is_bool = kind in {"float", "fullscreen", "pin", "center", "no_blur", "no_shadow", "no_anim", "no_focus"}
                payload = {
                    "id": current.get("id"),
                    "name": name.get_text().strip(),
                    "match_field": match.get_active_id(),
                    "match_value": match_value.get_text().strip(),
                    "effect": kind,
                    "value": value_toggle.get_active() if is_bool else value_entry.get_text().strip(),
                }
                try:
                    backup = save_rule(payload)
                    self.status.set_text(f"Rule saved and applied. Backup: {backup}")
                    self.refresh()
                    self.stack.set_visible_child_name("list")
                except (ModuleError, ValueError) as error:
                    self.status.set_text(str(error))
            save.connect("clicked", commit)
            actions.pack_start(back, False, False, 0)
            actions.pack_end(save, False, False, 0)
            page.pack_start(actions, False, False, 0)
            existing = self.stack.get_child_by_name("editor")
            if existing is not None:
                self.stack.remove(existing)
            self.stack.add_named(page, "editor")
            self.stack.set_visible_child_name("editor")
            self.show_all()
            update_value_widget()

        def remove_rule(self, _button, rule_id):
            try:
                backup = delete_rule(rule_id)
                self.status.set_text(f"Rule deleted. Backup: {backup}")
                self.refresh()
            except ModuleError as error:
                self.status.set_text(str(error))

    return WindowRulesPage()



def create_startup_apps_page(Gtk, Gdk, GLib):
    from startup_apps import list_startup_apps, add_startup_app, set_startup_enabled, remove_startup_app

    class StartupAppsPage(Gtk.Box):
        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.set_border_width(12)
            heading = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            title = Gtk.Label(label="Startup Applications")
            title.set_xalign(0)
            title.get_style_context().add_class("hd-section")
            heading.pack_start(title, True, True, 0)
            refresh = Gtk.Button(label="Refresh")
            refresh.connect("clicked", lambda *_: self.refresh())
            heading.pack_end(refresh, False, False, 0)
            self.pack_start(heading, False, False, 0)
            note = Gtk.Label(label="Manage applications launched when your user session starts. System entries are overridden safely in your user autostart directory; no system files are modified.")
            note.set_xalign(0)
            note.set_line_wrap(True)
            note.get_style_context().add_class("hd-muted")
            self.pack_start(note, False, False, 0)

            add_frame = Gtk.Frame(label="Add startup application")
            add_grid = Gtk.Grid(column_spacing=8, row_spacing=6)
            add_grid.set_border_width(10)
            self.name_entry = Gtk.Entry()
            self.name_entry.set_placeholder_text("Application name")
            self.command_entry = Gtk.Entry()
            self.command_entry.set_placeholder_text("Command, e.g. nm-applet")
            add_grid.attach(self.name_entry, 0, 0, 1, 1)
            add_grid.attach(self.command_entry, 1, 0, 2, 1)
            add_button = Gtk.Button(label="Add")
            add_button.get_style_context().add_class("suggested-action")
            add_button.connect("clicked", self.add)
            add_grid.attach(add_button, 3, 0, 1, 1)
            add_frame.add(add_grid)
            self.pack_start(add_frame, False, False, 0)

            self.rows = Gtk.ListBox()
            self.rows.set_selection_mode(Gtk.SelectionMode.NONE)
            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scroll.add(self.rows)
            self.pack_start(scroll, True, True, 0)
            self.status = Gtk.Label(label="")
            self.status.set_xalign(0)
            self.status.set_line_wrap(True)
            self.pack_start(self.status, False, False, 0)
            self.refresh()

        def refresh(self):
            try:
                for child in self.rows.get_children():
                    self.rows.remove(child)
                apps = list_startup_apps()
                for app in apps:
                    row = Gtk.ListBoxRow()
                    line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                    line.set_border_width(8)
                    details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
                    name = Gtk.Label(label=str(app["name"]))
                    name.set_xalign(0)
                    name.get_style_context().add_class("hd-section")
                    command = Gtk.Label(label=str(app["exec"]))
                    command.set_xalign(0)
                    command.set_line_wrap(True)
                    command.get_style_context().add_class("hd-muted")
                    scope = Gtk.Label(label=str(app["scope"]))
                    scope.get_style_context().add_class("hd-muted")
                    details.pack_start(name, False, False, 0)
                    details.pack_start(command, False, False, 0)
                    details.pack_start(scope, False, False, 0)
                    toggle = Gtk.Switch()
                    toggle.set_active(bool(app["enabled"]))
                    toggle.connect("notify::active", self.toggle, str(app["filename"]))
                    line.pack_start(details, True, True, 0)
                    line.pack_end(toggle, False, False, 0)
                    if app["scope"] == "user":
                        remove = Gtk.Button(label="Remove")
                        remove.connect("clicked", self.remove, str(app["filename"]))
                        line.pack_end(remove, False, False, 0)
                    row.add(line)
                    self.rows.add(row)
                self.rows.show_all()
                self.status.set_text(f"{len(apps)} startup entr(y/ies) found. Changes apply on your next login.")
            except ModuleError as error:
                self.status.set_text(str(error))

        def add(self, *_):
            try:
                filename = add_startup_app(self.name_entry.get_text(), self.command_entry.get_text())
                self.name_entry.set_text("")
                self.command_entry.set_text("")
                self.status.set_text(f"Added {filename}. It will launch at your next login.")
                self.refresh()
            except (ModuleError, ValueError) as error:
                self.status.set_text(str(error))

        def toggle(self, switch, _property, filename):
            try:
                set_startup_enabled(filename, switch.get_active())
                self.status.set_text("Startup preference saved.")
                self.refresh()
            except ModuleError as error:
                self.status.set_text(str(error))
                self.refresh()

        def remove(self, _button, filename):
            try:
                remove_startup_app(filename)
                self.status.set_text("User startup entry removed.")
                self.refresh()
            except ModuleError as error:
                self.status.set_text(str(error))

    return StartupAppsPage()


def create_user_services_page(Gtk, Gdk, GLib):
    from user_services import list_services, service_action, service_logs

    class UserServicesPage(Gtk.Box):
        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.set_border_width(12)
            self.services = []
            self.selected = None

            heading = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            title = Gtk.Label(label="User Services")
            title.set_xalign(0)
            title.get_style_context().add_class("hd-section")
            heading.pack_start(title, True, True, 0)
            refresh = Gtk.Button(label="Refresh")
            refresh.connect("clicked", lambda *_: self.refresh())
            heading.pack_end(refresh, False, False, 0)
            self.pack_start(heading, False, False, 0)

            note = Gtk.Label(label="Manage services in your systemd user session only. System services are not shown or modified. Start/stop affects the current session; enable/disable affects future logins.")
            note.set_xalign(0)
            note.set_line_wrap(True)
            note.get_style_context().add_class("hd-muted")
            self.pack_start(note, False, False, 0)

            split = Gtk.Paned.new(Gtk.Orientation.HORIZONTAL)
            split.set_wide_handle(True)
            self.pack_start(split, True, True, 0)
            self.rows = Gtk.ListBox()
            self.rows.set_selection_mode(Gtk.SelectionMode.SINGLE)
            self.rows.connect("row-selected", self.select_service)
            left_scroll = Gtk.ScrolledWindow()
            left_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            left_scroll.set_size_request(280, -1)
            left_scroll.add(self.rows)
            split.pack1(left_scroll, True, False)

            right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            right.set_border_width(10)
            self.name = Gtk.Label(label="Select a service")
            self.name.set_xalign(0)
            self.name.get_style_context().add_class("hd-section")
            right.pack_start(self.name, False, False, 0)
            self.description = Gtk.Label(label="Service description and current state appear here.")
            self.description.set_xalign(0)
            self.description.set_line_wrap(True)
            self.description.get_style_context().add_class("hd-muted")
            right.pack_start(self.description, False, False, 0)
            self.state = Gtk.Label(label="")
            self.state.set_xalign(0)
            right.pack_start(self.state, False, False, 0)

            actions = Gtk.Grid(column_spacing=6, row_spacing=6)
            self.action_buttons = {}
            for index, action in enumerate(("start", "stop", "restart", "enable", "disable", "logs")):
                label = "View logs" if action == "logs" else action.title()
                button = Gtk.Button(label=label)
                button.connect("clicked", self.run_action, action)
                actions.attach(button, index % 3, index // 3, 1, 1)
                self.action_buttons[action] = button
            right.pack_start(actions, False, False, 0)

            self.log_view = Gtk.TextView()
            self.log_view.set_editable(False)
            self.log_view.set_cursor_visible(False)
            self.log_view.set_monospace(True)
            self.log_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
            log_scroll = Gtk.ScrolledWindow()
            log_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
            log_scroll.set_min_content_height(220)
            log_scroll.add(self.log_view)
            right.pack_start(log_scroll, True, True, 0)
            split.pack2(right, True, False)

            self.status = Gtk.Label(label="")
            self.status.set_xalign(0)
            self.status.set_line_wrap(True)
            self.pack_start(self.status, False, False, 0)
            self.refresh()

        def refresh(self):
            previous = self.selected
            for child in self.rows.get_children():
                self.rows.remove(child)
            try:
                self.services = list_services()
                for item in self.services:
                    row = Gtk.ListBoxRow()
                    line = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                    line.set_border_width(8)
                    label = Gtk.Label(label=item["name"])
                    label.set_xalign(0)
                    label.set_ellipsize(3)
                    summary = Gtk.Label(label=f'{item["active_state"]} · {item["unit_file_state"]}')
                    summary.set_xalign(0)
                    summary.get_style_context().add_class("hd-muted")
                    line.pack_start(label, False, False, 0)
                    line.pack_start(summary, False, False, 0)
                    row.add(line)
                    row.unit_name = item["name"]
                    self.rows.add(row)
                self.rows.show_all()
                self.status.set_text(f"{len(self.services)} user service(s) found.")
                target = next((row for row in self.rows.get_children()
                               if getattr(row, "unit_name", None) == previous), None)
                if target is None and self.rows.get_children():
                    target = self.rows.get_children()[0]
                if target is not None:
                    self.rows.select_row(target)
                else:
                    self.selected = None
                    self.show_selected(None)
            except ModuleError as error:
                self.status.set_text(str(error))

        def select_service(self, _list, row):
            if row is None:
                return
            self.selected = row.unit_name
            item = next((entry for entry in self.services if entry["name"] == self.selected), None)
            self.show_selected(item)

        def show_selected(self, item):
            enabled = item is not None
            for button in self.action_buttons.values():
                button.set_sensitive(enabled)
            if not enabled:
                self.name.set_text("Select a service")
                self.description.set_text("No user services were found.")
                self.state.set_text("")
                return
            self.name.set_text(item["name"])
            self.description.set_text(item["description"] or "No description provided.")
            self.state.set_text(
                f'Runtime: {item["active_state"]} / {item["sub_state"] or "—"}    '
                f'At login: {item["unit_file_state"]}    Load: {item["load_state"]}'
            )
            self.action_buttons["start"].set_sensitive(item["active_state"] not in {"active", "activating"})
            self.action_buttons["stop"].set_sensitive(item["active_state"] in {"active", "activating"})
            self.action_buttons["enable"].set_sensitive(item["unit_file_state"] not in {"enabled", "static", "indirect"})
            self.action_buttons["disable"].set_sensitive(item["unit_file_state"] == "enabled")
            self.action_buttons["restart"].set_sensitive(item["active_state"] == "active")

        def run_action(self, _button, action):
            if not self.selected:
                return
            try:
                if action == "logs":
                    output = service_logs(self.selected, 100)
                    self.log_view.get_buffer().set_text(output or "No journal entries were returned.")
                    self.status.set_text(f"Showing recent logs for {self.selected}.")
                else:
                    message = service_action(self.selected, action)
                    self.status.set_text(message)
                    self.refresh()
            except ModuleError as error:
                self.status.set_text(str(error))

    return UserServicesPage()

def create_workspace_rules_page(Gtk, Gdk, GLib):
    from workspace_rules import list_rules, save_rule, delete_rule

    class WorkspaceRulesPage(Gtk.Box):
        BOOLS = (
            ("default", "Default workspace on its monitor", False),
            ("persistent", "Keep workspace alive when empty", True),
            ("no_border", "Disable window borders", False),
            ("no_shadow", "Disable window shadows", False),
            ("no_rounding", "Disable rounded corners", False),
            ("decorate", "Draw window decorations", True),
        )
        STRINGS = (
            ("monitor", "Monitor", "e.g. DP-1"),
            ("layout", "Layout", "dwindle, master or scrolling"),
            ("animation", "Animation", "e.g. slidevert"),
            ("default_name", "Default workspace name", "Optional display name"),
            ("gaps_in", "Inner gaps", "e.g. 4 or 4 6"),
            ("gaps_out", "Outer gaps", "e.g. 8 or 8 12"),
            ("float_gaps", "Floating gaps", "e.g. 4"),
            ("border_size", "Border size", "0–20"),
        )

        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.set_border_width(12)
            self.rules = []
            self.stack = Gtk.Stack()
            self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
            self.pack_start(self.stack, True, True, 0)

            listing = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            title = Gtk.Label(label="Workspace Rules")
            title.set_xalign(0)
            title.get_style_context().add_class("hd-section")
            header.pack_start(title, True, True, 0)
            refresh = Gtk.Button(label="Refresh")
            refresh.connect("clicked", lambda *_: self.refresh())
            header.pack_end(refresh, False, False, 0)
            add = Gtk.Button(label="Add rule")
            add.get_style_context().add_class("suggested-action")
            add.connect("clicked", lambda *_: self.edit_rule(None))
            header.pack_end(add, False, False, 0)
            listing.pack_start(header, False, False, 0)
            note = Gtk.Label(label="Assign workspaces to monitors and customize their layout, gaps and decorations. Rules are saved to a managed Lua block with a backup and automatic rollback if Hyprland rejects the configuration.")
            note.set_xalign(0)
            note.set_line_wrap(True)
            note.get_style_context().add_class("hd-muted")
            listing.pack_start(note, False, False, 0)
            self.rows = Gtk.ListBox()
            self.rows.set_selection_mode(Gtk.SelectionMode.NONE)
            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scroll.add(self.rows)
            listing.pack_start(scroll, True, True, 0)
            self.status = Gtk.Label(label="")
            self.status.set_xalign(0)
            self.status.set_line_wrap(True)
            listing.pack_start(self.status, False, False, 0)
            self.stack.add_named(listing, "list")
            self.refresh()

        def refresh(self):
            for child in self.rows.get_children():
                self.rows.remove(child)
            try:
                self.rules = list_rules()
                for rule in self.rules:
                    row = Gtk.ListBoxRow()
                    line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                    line.set_border_width(10)
                    details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
                    heading = Gtk.Label(label=rule["name"])
                    heading.set_xalign(0)
                    heading.get_style_context().add_class("hd-section")
                    selector = Gtk.Label(label=rule["workspace"])
                    selector.set_xalign(0)
                    selector.get_style_context().add_class("hd-muted")
                    summary = Gtk.Label(label=", ".join(rule["values"].keys()))
                    summary.set_xalign(0)
                    summary.set_line_wrap(True)
                    summary.get_style_context().add_class("hd-muted")
                    details.pack_start(heading, False, False, 0)
                    details.pack_start(selector, False, False, 0)
                    details.pack_start(summary, False, False, 0)
                    line.pack_start(details, True, True, 0)
                    edit = Gtk.Button(label="Edit")
                    edit.connect("clicked", lambda _b, item=rule: self.edit_rule(item))
                    remove = Gtk.Button(label="Delete")
                    remove.connect("clicked", self.remove_rule, rule["id"])
                    line.pack_end(remove, False, False, 0)
                    line.pack_end(edit, False, False, 0)
                    row.add(line)
                    self.rows.add(row)
                self.rows.show_all()
                self.status.set_text(f"{len(self.rules)} managed workspace rule(s).")
            except ModuleError as error:
                self.status.set_text(str(error))

        def edit_rule(self, rule):
            current = dict(rule or {})
            values = current.get("values", {})
            page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            page.set_border_width(10)
            title = Gtk.Label(label="Edit workspace rule" if rule else "New workspace rule")
            title.set_xalign(0)
            title.get_style_context().add_class("hd-section")
            page.pack_start(title, False, False, 0)
            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
            body.set_border_width(4)
            scroll.add(body)
            page.pack_start(scroll, True, True, 0)

            def entry(label_text, value="", placeholder=""):
                label = Gtk.Label(label=label_text)
                label.set_xalign(0)
                body.pack_start(label, False, False, 0)
                widget = Gtk.Entry()
                widget.set_text(str(value))
                widget.set_placeholder_text(placeholder)
                body.pack_start(widget, False, False, 0)
                return widget

            name = entry("Rule name", current.get("name", ""), "e.g. coding")
            selector = entry("Workspace selector", current.get("workspace", ""), "2, name:coding, special:scratchpad")
            fields = {}
            for key, label_text, placeholder in self.STRINGS:
                fields[key] = entry(label_text, values.get(key, ""), placeholder)
            toggles = {}
            for key, label_text, default in self.BOOLS:
                toggle = Gtk.CheckButton(label=label_text)
                toggle.set_active(bool(values.get(key, default)))
                body.pack_start(toggle, False, False, 0)
                toggles[key] = toggle

            actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            back = Gtk.Button(label="Back")
            back.connect("clicked", lambda *_: self.stack.set_visible_child_name("list"))
            save = Gtk.Button(label="Save rule")
            save.get_style_context().add_class("suggested-action")
            def commit(*_):
                updated = {key: widget.get_text().strip() for key, widget in fields.items() if widget.get_text().strip()}
                for key, widget in toggles.items():
                    updated[key] = widget.get_active()
                payload = {"id": current.get("id"), "name": name.get_text().strip(),
                           "workspace": selector.get_text().strip(), "values": updated}
                try:
                    backup = save_rule(payload)
                    self.status.set_text(f"Workspace rule saved and applied. Backup: {backup}")
                    self.refresh()
                    self.stack.set_visible_child_name("list")
                except (ModuleError, ValueError) as error:
                    self.status.set_text(str(error))
            save.connect("clicked", commit)
            actions.pack_start(back, False, False, 0)
            actions.pack_end(save, False, False, 0)
            page.pack_start(actions, False, False, 0)
            existing = self.stack.get_child_by_name("editor")
            if existing is not None:
                self.stack.remove(existing)
            self.stack.add_named(page, "editor")
            self.stack.set_visible_child_name("editor")
            self.show_all()

        def remove_rule(self, _button, rule_id):
            try:
                backup = delete_rule(rule_id)
                self.status.set_text(f"Workspace rule deleted. Backup: {backup}")
                self.refresh()
            except ModuleError as error:
                self.status.set_text(str(error))

    return WorkspaceRulesPage()


def create_device_settings_page(Gtk, Gdk, GLib):
    from hyprland_controls import list_input_devices
    from device_settings import list_device_settings, save_device_settings, delete_device_settings

    class DeviceSettingsPage(Gtk.Box):
        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.set_border_width(12)
            self.profiles = {}
            title = Gtk.Label(label="Per-device Input Profiles")
            title.set_xalign(0)
            title.get_style_context().add_class("hd-section")
            self.pack_start(title, False, False, 0)
            note = Gtk.Label(label="Create separate overrides for each connected keyboard, mouse or touch device. Hyprland applies these settings by the exact device name reported by its device inventory.")
            note.set_xalign(0)
            note.set_line_wrap(True)
            note.get_style_context().add_class("hd-muted")
            self.pack_start(note, False, False, 0)

            form = Gtk.Grid(column_spacing=12, row_spacing=10)
            form.set_border_width(10)
            self.device = Gtk.ComboBoxText()
            form.attach(Gtk.Label(label="Device"), 0, 0, 1, 1)
            form.attach(self.device, 1, 0, 2, 1)
            self.sensitivity = Gtk.SpinButton(
                adjustment=Gtk.Adjustment(value=0, lower=-1, upper=1, step_increment=0.05, page_increment=0.2),
                climb_rate=0.05, digits=2,
            )
            form.attach(Gtk.Label(label="Pointer sensitivity"), 0, 1, 1, 1)
            form.attach(self.sensitivity, 1, 1, 1, 1)
            self.accel = Gtk.ComboBoxText()
            for key, label in (("default", "System default"), ("adaptive", "Adaptive"), ("flat", "Flat"), ("custom", "Custom")):
                self.accel.append(key, label)
            form.attach(Gtk.Label(label="Acceleration profile"), 0, 2, 1, 1)
            form.attach(self.accel, 1, 2, 1, 1)
            self.enabled = Gtk.CheckButton(label="Device enabled")
            self.keybinds = Gtk.CheckButton(label="Allow keybinds from this device")
            self.natural = Gtk.CheckButton(label="Natural scrolling")
            self.left = Gtk.CheckButton(label="Left-handed mouse")
            for index, widget in enumerate((self.enabled, self.keybinds, self.natural, self.left)):
                form.attach(widget, (index % 2) * 2, 3 + index // 2, 2, 1)
            self.pack_start(form, False, False, 0)

            actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            save = Gtk.Button(label="Save, back up & apply")
            save.get_style_context().add_class("suggested-action")
            save.connect("clicked", self.save)
            remove = Gtk.Button(label="Remove profile")
            remove.connect("clicked", self.remove)
            refresh = Gtk.Button(label="Refresh devices")
            refresh.connect("clicked", lambda *_: self.refresh())
            actions.pack_start(save, False, False, 0)
            actions.pack_start(remove, False, False, 0)
            actions.pack_end(refresh, False, False, 0)
            self.pack_start(actions, False, False, 0)
            self.status = Gtk.Label(label="")
            self.status.set_xalign(0)
            self.status.set_line_wrap(True)
            self.pack_start(self.status, False, False, 0)
            self.device.connect("changed", self.load_profile)
            self.refresh()

        def refresh(self):
            try:
                devices = list_input_devices()
                self.profiles = list_device_settings()
                current = self.device.get_active_text()
                self.device.remove_all()
                for item in devices:
                    self.device.append_text(item["name"])
                names = [item["name"] for item in devices]
                if names:
                    self.device.set_active(names.index(current) if current in names else 0)
                else:
                    self.status.set_text("No connected input devices were reported by Hyprland.")
                self.load_profile()
            except ModuleError as error:
                self.status.set_text(str(error))

        def load_profile(self, *_):
            name = self.device.get_active_text()
            values = self.profiles.get(name, {})
            self.sensitivity.set_value(float(values.get("sensitivity", 0)))
            self.accel.set_active_id(values.get("accel_profile", "") or "default")
            self.enabled.set_active(bool(values.get("enabled", True)))
            self.keybinds.set_active(bool(values.get("keybinds", True)))
            self.natural.set_active(bool(values.get("natural_scroll", False)))
            self.left.set_active(bool(values.get("left_handed", False)))

        def save(self, *_):
            name = self.device.get_active_text()
            if not name:
                self.status.set_text("Select a connected device first.")
                return
            values = {
                "sensitivity": self.sensitivity.get_value(),
                "accel_profile": "" if self.accel.get_active_id() == "default" else self.accel.get_active_id(),
                "enabled": self.enabled.get_active(),
                "keybinds": self.keybinds.get_active(),
                "natural_scroll": self.natural.get_active(),
                "left_handed": self.left.get_active(),
            }
            try:
                backup = save_device_settings(name, values)
                self.profiles = list_device_settings()
                self.status.set_text("Device profile saved and applied. Backup: " + backup)
            except ModuleError as error:
                self.status.set_text(str(error))

        def remove(self, *_):
            name = self.device.get_active_text()
            if not name:
                return
            try:
                backup = delete_device_settings(name)
                self.profiles = list_device_settings()
                self.load_profile()
                self.status.set_text("Device profile removed. Backup: " + backup)
            except ModuleError as error:
                self.status.set_text(str(error))

    return DeviceSettingsPage()


def create_display_settings_page(Gtk, Gdk, GLib):
    import re
    from pathlib import Path
    from display_settings import list_display_rules, save_display_rule
    from window_workspace import list_monitors
    from hyprland_config import BACKUP_DIR, restore_backup

    class DisplaySettingsPage(Gtk.Box):
        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.set_border_width(12)
            self.monitors = []
            self.rules = {}
            self.pending_backup = None
            self.timer_id = None
            self.remaining = 0
            self.connect("destroy", self.rollback_if_pending)

            title = Gtk.Label(label="Display Settings")
            title.set_xalign(0)
            title.get_style_context().add_class("hd-section")
            self.pack_start(title, False, False, 0)
            note = Gtk.Label(label="Choose a connected display, resolution, refresh rate, scale, position, rotation, VRR and color profile. Applying starts a 15-second preview; changes automatically revert unless you confirm them.")
            note.set_xalign(0)
            note.set_line_wrap(True)
            note.get_style_context().add_class("hd-muted")
            self.pack_start(note, False, False, 0)

            grid = Gtk.Grid(column_spacing=12, row_spacing=10)
            grid.set_border_width(10)
            self.output = Gtk.ComboBoxText()
            self.mode = Gtk.ComboBoxText()
            self.scale = Gtk.SpinButton(
                adjustment=Gtk.Adjustment(value=1, lower=0.5, upper=4, step_increment=0.05, page_increment=0.25),
                climb_rate=0.05, digits=2,
            )
            self.position = Gtk.Entry()
            self.position.set_placeholder_text("auto or 0x0")
            self.transform = Gtk.ComboBoxText()
            for value, label in enumerate(("Normal", "90°", "180°", "270°", "Flipped", "Flipped 90°", "Flipped 180°", "Flipped 270°")):
                self.transform.append(str(value), label)
            self.vrr = Gtk.ComboBoxText()
            for value, label in (("0","Off"),("1","On"),("2","Fullscreen only"),("3","Fullscreen video/game")):
                self.vrr.append(value, label)
            self.bitdepth = Gtk.ComboBoxText()
            self.bitdepth.append("8", "8-bit")
            self.bitdepth.append("10", "10-bit")
            self.cm = Gtk.ComboBoxText()
            for value in ("auto", "srgb", "dcip3", "dp3", "adobe", "wide", "edid", "hdr", "hdredid"):
                self.cm.append(value, value.upper() if value in {"srgb", "hdr"} else value)
            for row, (label, widget) in enumerate((
                ("Display output", self.output), ("Resolution / refresh", self.mode),
                ("Scale", self.scale), ("Position", self.position),
                ("Rotation", self.transform), ("Variable refresh rate", self.vrr),
                ("Color depth", self.bitdepth), ("Color profile", self.cm),
            )):
                caption = Gtk.Label(label=label)
                caption.set_xalign(0)
                grid.attach(caption, 0, row, 1, 1)
                grid.attach(widget, 1, row, 2, 1)
            self.pack_start(grid, False, False, 0)

            actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            apply_button = Gtk.Button(label="Apply 15-second preview")
            apply_button.get_style_context().add_class("suggested-action")
            apply_button.connect("clicked", self.apply_preview)
            self.keep = Gtk.Button(label="Keep changes")
            self.keep.set_sensitive(False)
            self.keep.connect("clicked", self.keep_changes)
            self.revert = Gtk.Button(label="Revert now")
            self.revert.set_sensitive(False)
            self.revert.connect("clicked", self.revert_changes)
            refresh = Gtk.Button(label="Refresh")
            refresh.connect("clicked", lambda *_: self.refresh())
            actions.pack_start(apply_button, False, False, 0)
            actions.pack_start(self.keep, False, False, 0)
            actions.pack_start(self.revert, False, False, 0)
            actions.pack_end(refresh, False, False, 0)
            self.pack_start(actions, False, False, 0)
            self.status = Gtk.Label(label="")
            self.status.set_xalign(0)
            self.status.set_line_wrap(True)
            self.pack_start(self.status, False, False, 0)
            self.output.connect("changed", self.load_output)
            self.refresh()

        def refresh(self):
            try:
                self.monitors = list_monitors()
                self.rules = list_display_rules()
                current = self.output.get_active_text()
                self.output.remove_all()
                for monitor in self.monitors:
                    self.output.append_text(monitor["name"])
                if self.monitors:
                    names = [item["name"] for item in self.monitors]
                    self.output.set_active(names.index(current) if current in names else 0)
                    self.status.set_text(f"{len(self.monitors)} connected display(s).")
                else:
                    self.status.set_text("No connected displays were reported by Hyprland.")
            except ModuleError as error:
                self.status.set_text(str(error))

        def load_output(self, *_):
            name = self.output.get_active_text()
            monitor = next((item for item in self.monitors if item["name"] == name), None)
            if not monitor:
                return
            self.mode.remove_all()
            for preset in ("preferred", "highres", "highrr", "maxwidth"):
                self.mode.append(preset, preset.title())
            available = sorted({re.sub(r"Hz$", "", item) for item in monitor["available_modes"]})
            for mode in available:
                self.mode.append(mode, mode)
            rule = self.rules.get(name, {})
            self.mode.set_active_id(rule.get("mode", "preferred"))
            if self.mode.get_active_id() is None:
                current = f'{monitor["width"]}x{monitor["height"]}@{monitor["refresh_rate"]:.2f}'.rstrip("0").rstrip(".")
                self.mode.set_active_id(current if current in available else "preferred")
            self.scale.set_value(float(rule.get("scale", monitor["scale"])))
            self.position.set_text(rule.get("position", f'{monitor["x"]}x{monitor["y"]}'))
            self.transform.set_active_id(str(rule.get("transform", monitor["transform"])))
            self.vrr.set_active_id(str(rule.get("vrr", 0)))
            self.bitdepth.set_active_id(str(rule.get("bitdepth", 8)))
            self.cm.set_active_id(rule.get("cm", "srgb"))

        def apply_preview(self, *_):
            if self.pending_backup:
                self.revert_changes()
            output = self.output.get_active_text()
            if not output:
                self.status.set_text("Select a connected display first.")
                return
            try:
                rule = {
                    "output": output,
                    "mode": self.mode.get_active_id() or "preferred",
                    "position": self.position.get_text().strip() or "auto",
                    "scale": self.scale.get_value(),
                    "transform": int(self.transform.get_active_id() or "0"),
                    "vrr": int(self.vrr.get_active_id() or "0"),
                    "bitdepth": int(self.bitdepth.get_active_id() or "8"),
                    "cm": self.cm.get_active_id() or "srgb",
                }
                backup_name = save_display_rule(rule)
                self.pending_backup = str(Path(BACKUP_DIR) / backup_name)
                self.remaining = 15
                self.keep.set_sensitive(True)
                self.revert.set_sensitive(True)
                self.status.set_text("Preview active. Confirm within 15 seconds or the previous display configuration will be restored.")
                self.timer_id = GLib.timeout_add_seconds(1, self.countdown)
            except (ModuleError, ValueError) as error:
                self.status.set_text(str(error))

        def countdown(self):
            if not self.pending_backup:
                self.timer_id = None
                return False
            self.remaining -= 1
            if self.remaining <= 0:
                self.timer_id = None
                self.revert_changes()
                return False
            self.status.set_text(f"Display preview: {self.remaining} seconds remaining. Keep changes or wait for automatic rollback.")
            return True

        def keep_changes(self, *_):
            if self.timer_id:
                GLib.source_remove(self.timer_id)
                self.timer_id = None
            self.pending_backup = None
            self.keep.set_sensitive(False)
            self.revert.set_sensitive(False)
            self.status.set_text("Display changes confirmed and saved.")

        def revert_changes(self, *_):
            backup = self.pending_backup
            if not backup:
                return
            if self.timer_id:
                GLib.source_remove(self.timer_id)
                self.timer_id = None
            try:
                restore_backup(backup)
                self.pending_backup = None
                self.keep.set_sensitive(False)
                self.revert.set_sensitive(False)
                self.status.set_text("Previous display configuration restored.")
                self.refresh()
            except ModuleError as error:
                self.status.set_text("Display rollback failed; retry Revert now. " + str(error))

        def rollback_if_pending(self, *_):
            if self.pending_backup:
                try:
                    restore_backup(self.pending_backup)
                except ModuleError:
                    pass

    return DisplaySettingsPage()


def create_system_monitor_page(Gtk, Gdk, GLib):
    from system_monitor import (
        collect_snapshot, load_alert_config, load_widget_config,
        save_alert_config, save_widget_config, terminate_process,
    )
    from gi.repository import GObject
    import os
    import time
    import shutil
    import subprocess

    class ActivityPage(Gtk.Box):
        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.set_border_width(14)
            self._busy = False
            self._previous = None
            self._last_time = time.monotonic()
            self._process_rates = {}
            self._history = {"cpu": [], "cpu_temp": [], "memory": [], "gpu": [], "gpu_edge": [], "gpu_hotspot": [], "disk_temp": [], "network": [], "network_tx": [], "disk_read": [], "disk_write": []}
            self._metric_charts = {}

            self.notebook = Gtk.Notebook()
            self.pack_start(self.notebook, True, True, 0)
            self._build_overview(Gtk)
            self._build_apps(Gtk)
            self._build_services(Gtk)
            self._build_processes(Gtk)
            self._build_hardware(Gtk)
            self._build_thermals(Gtk)
            self._build_alerts(Gtk)
            self._build_widget_settings(Gtk)

            self.refresh()
            self.timer_id = GLib.timeout_add_seconds(2, self.refresh)

        def _tab(self, title):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            box.set_border_width(8)
            self.notebook.append_page(box, Gtk.Label(label=title))
            return box

        def _build_overview(self, Gtk):
            page = self._tab("Overview")
            page.set_spacing(10)
            page.set_border_width(10)

            header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            heading = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            title = Gtk.Label(label="SYSTEM OVERVIEW")
            title.set_xalign(0)
            title.get_style_context().add_class("hd-monitor-title")
            subtitle = Gtk.Label(label="Live telemetry · 2 second sampling")
            subtitle.set_xalign(0)
            subtitle.get_style_context().add_class("hd-muted")
            heading.pack_start(title, False, False, 0)
            heading.pack_start(subtitle, False, False, 0)
            header.pack_start(heading, True, True, 0)
            self.overview_live = Gtk.Label(label="●  LIVE")
            self.overview_live.get_style_context().add_class("hd-live")
            header.pack_end(self.overview_live, False, False, 4)
            page.pack_start(header, False, False, 0)

            self._main_metric = "cpu"
            self._metric_charts = {}
            metrics = (
                ("cpu", "CPU UTILIZATION", "Load + package temperature", "percent"),
                ("memory", "MEMORY PRESSURE", "Physical memory", "percent"),
                ("gpu", "GPU UTILIZATION", "Load + edge + hotspot", "percent"),
                ("disk_temp", "DRIVE TEMPERATURE", "Highest reported drive sensor", "temperature"),
                ("network", "NETWORK INBOUND", "Download throughput", "throughput"),
                ("network_tx", "NETWORK OUTBOUND", "Upload throughput", "throughput"),
                ("disk_read", "DISK READ", "Storage throughput", "throughput"),
                ("disk_write", "DISK WRITE", "Storage throughput", "throughput"),
            )
            self._metric_meta = {key: (label, hint, kind) for key, label, hint, kind in metrics}
            chart_grid = Gtk.Grid()
            chart_grid.set_column_spacing(9)
            chart_grid.set_row_spacing(9)
            chart_grid.set_column_homogeneous(True)
            for index, (key, label_text, hint_text, kind) in enumerate(metrics):
                tile = Gtk.EventBox()
                tile.set_visible_window(True)
                tile.get_style_context().add_class("hd-monitor-tile")
                tile.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK)
                tile.connect("button-release-event", self._metric_clicked, key)
                content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                content.set_border_width(10)
                top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                label = Gtk.Label(label=label_text)
                label.set_xalign(0)
                label.get_style_context().add_class("hd-monitor-label")
                top.pack_start(label, True, True, 0)
                marker = Gtk.Label(label="●")
                marker.get_style_context().add_class("hd-monitor-marker-" + key.replace("_", "-"))
                top.pack_end(marker, False, False, 0)
                value = Gtk.Label(label="—")
                value.set_xalign(0)
                value.set_line_wrap(True)
                value.get_style_context().add_class("hd-monitor-value")
                hint = Gtk.Label(label=hint_text)
                hint.set_xalign(0)
                hint.get_style_context().add_class("hd-muted")
                drawing = Gtk.DrawingArea()
                drawing.set_size_request(150, 54)
                drawing.set_tooltip_text("Select this metric to inspect its full history")
                drawing.connect("draw", self._draw_chart, key)
                content.pack_start(top, False, False, 0)
                content.pack_start(value, False, False, 0)
                summary = Gtk.Label(label="") if key == "memory" else None
                if summary is not None:
                    summary.set_xalign(0)
                    summary.get_style_context().add_class("hd-monitor-summary")
                    content.pack_start(summary, False, False, 0)
                content.pack_start(hint, False, False, 0)
                content.pack_start(drawing, True, True, 0)
                tile.add(content)
                chart_grid.attach(tile, index % 3, index // 3, 1, 1)
                self._metric_charts[key] = {
                    "drawing": drawing, "value": value, "summary": summary, "tile": tile,
                    "label": label_text, "kind": kind,
                }
            page.pack_start(chart_grid, False, False, 0)

            detail_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            detail_card.get_style_context().add_class("hd-monitor-detail")
            detail_card.set_border_width(12)
            detail_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.main_chart_title = Gtk.Label(label="CPU UTILIZATION")
            self.main_chart_title.set_xalign(0)
            self.main_chart_title.get_style_context().add_class("hd-monitor-detail-title")
            self.main_chart_value = Gtk.Label(label="—")
            self.main_chart_value.set_xalign(1)
            self.main_chart_value.set_line_wrap(True)
            self.main_chart_value.get_style_context().add_class("hd-monitor-value")
            detail_header.pack_start(self.main_chart_title, True, True, 0)
            detail_header.pack_end(self.main_chart_value, False, False, 0)
            self.main_chart = Gtk.DrawingArea()
            self.main_chart.set_size_request(-1, 210)
            self.main_chart.connect("draw", self._draw_main_chart)
            detail_card.pack_start(detail_header, False, False, 0)
            detail_card.pack_start(self.main_chart, True, True, 0)
            self.main_chart_legend = Gtk.Label(label="")
            self.main_chart_legend.set_use_markup(True)
            self.main_chart_legend.set_xalign(0)
            self.main_chart_legend.get_style_context().add_class("hd-muted")
            detail_card.pack_start(self.main_chart_legend, False, False, 0)
            page.pack_start(detail_card, True, True, 0)
            self._select_metric("cpu")

            self.overview_status = Gtk.Label(label="Waiting for telemetry…")
            self.overview_status.set_xalign(0)
            self.overview_status.get_style_context().add_class("hd-muted")
            page.pack_start(self.overview_status, False, False, 0)

        def _metric_clicked(self, _widget, event, key):
            self._select_metric(key)
            if event.type == Gdk.EventType.DOUBLE_BUTTON_PRESS:
                self._show_metric_detail(key)
                return True
            return False

        def _make_tree(self, Gtk, columns, icon_column=False):
            store = Gtk.ListStore(int, str, str, float, GObject.TYPE_UINT64, str, str, GObject.TYPE_UINT64, GObject.TYPE_UINT64, int, int)
            tree = Gtk.TreeView(model=store)
            tree.set_headers_visible(True)
            for label, index, width in columns:
                if icon_column and index == 2:
                    column = Gtk.TreeViewColumn(label)
                    icon_renderer = Gtk.CellRendererPixbuf()
                    column.pack_start(icon_renderer, False)
                    column.add_attribute(icon_renderer, "icon-name", 1)
                    renderer = Gtk.CellRendererText()
                    column.pack_start(renderer, True)
                    column.add_attribute(renderer, "text", index)
                else:
                    renderer = Gtk.CellRendererText()
                    column = Gtk.TreeViewColumn(label, renderer, text=index)
                column.set_resizable(True)
                column.set_min_width(width)
                tree.append_column(column)
            return store, tree

        def _build_apps(self, Gtk):
            page = self._tab("Applications")
            note = Gtk.Label(label="Running applications and resource totals. Expand or collapse each application independently to inspect its process rows.")
            note.set_xalign(0)
            note.get_style_context().add_class("hd-muted")
            page.pack_start(note, False, False, 0)
            self.app_search = Gtk.SearchEntry()
            self.app_search.set_placeholder_text("Filter applications and process names")
            self.app_search.connect("search-changed", lambda *_: self._update_app_rows())
            page.pack_start(self.app_search, False, False, 0)
            self.app_store = Gtk.TreeStore(int, str, str, float, GObject.TYPE_UINT64, str, str, GObject.TYPE_UINT64, GObject.TYPE_UINT64, int, int)
            self.app_tree = Gtk.TreeView(model=self.app_store)
            for title_text, index, width in (
                ("Application / Process", 2, 220), ("CPU %", 3, 80), ("Memory", 4, 100),
                ("GPU", 6, 65), ("Processes", 5, 85), ("Read", 7, 90), ("Write", 8, 95),
            ):
                if index == 2:
                    column = Gtk.TreeViewColumn(title_text)
                    icon_renderer = Gtk.CellRendererPixbuf()
                    column.pack_start(icon_renderer, False)
                    column.add_attribute(icon_renderer, "icon-name", 1)
                    renderer = Gtk.CellRendererText()
                    column.pack_start(renderer, True)
                    column.add_attribute(renderer, "text", index)
                else:
                    renderer = Gtk.CellRendererText()
                    column = Gtk.TreeViewColumn(title_text, renderer)
                    if index in (4, 7, 8):
                        column.set_cell_data_func(renderer, self._format_byte_cell, index)
                    else:
                        column.add_attribute(renderer, "text", index)
                column.set_resizable(True)
                column.set_min_width(width)
                column.set_sort_column_id(index)
                self.app_tree.append_column(column)
            self.app_tree.get_selection().connect("changed", self.app_selected)
            self.app_tree.connect("row-activated", self.open_app_processes)
            scroll = Gtk.ScrolledWindow()
            scroll.set_min_content_height(360)
            scroll.add(self.app_tree)
            page.pack_start(scroll, True, True, 0)
            self.app_detail = Gtk.Label(label="Select an application to inspect its process group.")
            self.app_detail.set_xalign(0)
            self.app_detail.set_line_wrap(True)
            self.app_detail.set_selectable(True)
            page.pack_start(self.app_detail, False, False, 0)
            self.status = Gtk.Label(label="Live sampling every 2 seconds · user-owned processes only")
            self.status.set_xalign(0)
            self.status.get_style_context().add_class("hd-muted")
            page.pack_start(self.status, False, False, 0)

        def _build_services(self, Gtk):
            page = self._tab("Services")
            self.service_store = Gtk.ListStore(str, str, float, GObject.TYPE_UINT64, int, int, str)
            self.service_tree = Gtk.TreeView(model=self.service_store)
            for title_text, index, width in (
                ("User service", 0, 230), ("State", 1, 120), ("CPU %", 2, 80),
                ("Memory", 3, 110), ("Tasks", 4, 75), ("Main PID", 5, 85),
                ("Description", 6, 280),
            ):
                renderer = Gtk.CellRendererText()
                column = Gtk.TreeViewColumn(title_text, renderer)
                if index == 3:
                    column.set_cell_data_func(renderer, self._format_byte_cell, index)
                else:
                    column.add_attribute(renderer, "text", index)
                column.set_resizable(True)
                column.set_min_width(width)
                column.set_sort_column_id(index)
                self.service_tree.append_column(column)
            scroll = Gtk.ScrolledWindow()
            scroll.add(self.service_tree)
            page.pack_start(scroll, True, True, 0)
            self.service_status = Gtk.Label(label="User systemd services · live CPU and memory counters")
            self.service_status.set_xalign(0)
            page.pack_start(self.service_status, False, False, 0)

        def _update_services(self, snapshot):
            now = time.monotonic()
            elapsed = max(0.001, now - getattr(self, "_service_sample_time", now))
            previous = getattr(self, "_service_cpu_previous", {})
            current = {}
            self.service_store.clear()
            services = snapshot.get("user_services", [])
            for item in services:
                unit = item["unit"]
                cpu_ns = item.get("cpu_ns", 0)
                old_ns = previous.get(unit, cpu_ns)
                cpu_percent = max(0.0, (cpu_ns - old_ns) / (elapsed * 1_000_000_000) * 100)
                current[unit] = cpu_ns
                self.service_store.append((unit, item.get("active", "—") + " / " + item.get("sub", "—"),
                    cpu_percent, item.get("memory_bytes", 0), item.get("tasks", 0),
                    item.get("main_pid", 0), item.get("description", "")))
            self._service_cpu_previous = current
            self._service_sample_time = now
            self.service_status.set_text(f"{len(services)} user services · systemd resource accounting")

        def _build_processes(self, Gtk):
            page = self._tab("Processes")
            tools = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.process_search = Gtk.SearchEntry()
            self.process_search.set_placeholder_text("Filter process name, PID or command")
            self.process_search.connect("search-changed", lambda *_: self._filter_processes())
            tools.pack_start(self.process_search, True, True, 0)
            self.end_button = Gtk.Button(label="End selected process")
            self.end_button.get_style_context().add_class("destructive-action")
            self.end_button.connect("clicked", self.end_selected)
            tools.pack_end(self.end_button, False, False, 0)
            page.pack_start(tools, False, False, 0)
            self.process_store, self.process_tree = self._make_tree(Gtk, [
                ("PID", 0, 70), ("Process", 2, 190), ("PPID", 10, 70), ("CPU %", 3, 75),
                ("RAM", 4, 90), ("State", 5, 65), ("Read", 7, 80), ("Write", 8, 80),
            ], icon_column=True)
            self.process_tree.get_selection().connect("changed", self.process_selected)
            scroll = Gtk.ScrolledWindow()
            scroll.add(self.process_tree)
            page.pack_start(scroll, True, True, 0)
            self.process_detail = Gtk.Label(label="Select a process for executable, arguments, file descriptors and I/O details.")
            self.process_detail.set_xalign(0)
            self.process_detail.set_line_wrap(True)
            self.process_detail.set_selectable(True)
            page.pack_start(self.process_detail, False, False, 0)

        def _visual_card(self, Gtk, title, subtitle=""):
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            card.get_style_context().add_class("hd-card")
            card.set_border_width(14)
            heading = Gtk.Label(label=title)
            heading.set_xalign(0)
            heading.get_style_context().add_class("hd-muted")
            card.pack_start(heading, False, False, 0)
            if subtitle:
                hint = Gtk.Label(label=subtitle)
                hint.set_xalign(0)
                hint.set_line_wrap(True)
                hint.get_style_context().add_class("hd-muted")
                card.pack_start(hint, False, False, 0)
            return card

        def _value_row(self, Gtk, parent, label, value="—"):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            name = Gtk.Label(label=label)
            name.set_xalign(0)
            name.get_style_context().add_class("hd-muted")
            result = Gtk.Label(label=str(value))
            result.set_xalign(1)
            result.set_selectable(True)
            result.get_style_context().add_class("hd-metric")
            row.pack_start(name, True, True, 0)
            row.pack_end(result, False, False, 0)
            parent.pack_start(row, False, False, 0)
            return result

        def _build_thermals(self, Gtk):
            page = self._tab("Thermals")
            note = Gtk.Label(label="Live thermal map · temperature, fan speed and power channels reported by the kernel and GPU driver.")
            note.set_xalign(0)
            note.set_line_wrap(True)
            page.pack_start(note, False, False, 0)
            self.thermal_grid = Gtk.FlowBox()
            self.thermal_grid.set_selection_mode(Gtk.SelectionMode.NONE)
            self.thermal_grid.set_max_children_per_line(3)
            self.thermal_grid.set_min_children_per_line(1)
            self.thermal_grid.set_column_spacing(10)
            self.thermal_grid.set_row_spacing(10)
            self.thermal_grid.set_homogeneous(True)
            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scroll.add(self.thermal_grid)
            page.pack_start(scroll, True, True, 0)
            self.thermal_cards = {}
            self.thermal_summary = Gtk.Label(label="Waiting for thermal telemetry…")
            self.thermal_summary.set_xalign(0)
            self.thermal_summary.set_line_wrap(True)
            page.pack_start(self.thermal_summary, False, False, 0)


        def _build_alerts(self, Gtk):
            page = self._tab("Alerts")
            self.alert_config = load_alert_config()
            self._alert_last_sent = {}
            intro = Gtk.Label(label="Resource alerts run only while Activity Center is open. Notifications are rate-limited and unavailable sensors are ignored.")
            intro.set_xalign(0)
            intro.set_line_wrap(True)
            intro.get_style_context().add_class("hd-muted")
            page.pack_start(intro, False, False, 0)
            card = self._visual_card(Gtk, "ALERT THRESHOLDS", "Notify when a live resource reaches its configured limit")
            enabled_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            enabled_label = Gtk.Label(label="Enable resource notifications")
            enabled_label.set_xalign(0)
            self.alert_enabled = Gtk.Switch()
            self.alert_enabled.set_active(self.alert_config["enabled"])
            enabled_row.pack_start(enabled_label, True, True, 0)
            enabled_row.pack_end(self.alert_enabled, False, False, 0)
            card.pack_start(enabled_row, False, False, 0)
            self.alert_controls = {}
            for key, label, minimum, maximum in (
                ("cpu_percent", "CPU utilization (%)", 5, 100),
                ("memory_percent", "RAM utilization (%)", 5, 100),
                ("gpu_hotspot_c", "GPU hotspot (°C)", 10, 120),
                ("disk_temperature_c", "Drive temperature (°C)", 10, 120),
                ("cooldown_seconds", "Repeat notification after (seconds)", 10, 600),
            ):
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                title = Gtk.Label(label=label)
                title.set_xalign(0)
                adjustment = Gtk.Adjustment.new(self.alert_config[key], minimum, maximum, 1, 5, 0)
                control = Gtk.SpinButton(adjustment=adjustment, climb_rate=1, digits=0)
                control.set_width_chars(6)
                row.pack_start(title, True, True, 0)
                row.pack_end(control, False, False, 0)
                card.pack_start(row, False, False, 0)
                self.alert_controls[key] = control
            page.pack_start(card, False, False, 0)
            actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            save = Gtk.Button(label="Save alert settings")
            save.get_style_context().add_class("suggested-action")
            save.connect("clicked", self._save_alerts)
            actions.pack_start(save, False, False, 0)
            self.alert_status = Gtk.Label(label="No alert has fired in this session.")
            self.alert_status.set_xalign(0)
            self.alert_status.get_style_context().add_class("hd-muted")
            actions.pack_start(self.alert_status, True, True, 0)
            page.pack_start(actions, False, False, 0)

        def _save_alerts(self, *_):
            values = {"enabled": self.alert_enabled.get_active()}
            values.update({key: control.get_value_as_int() for key, control in self.alert_controls.items()})
            try:
                self.alert_config = save_alert_config(values)
                self.alert_status.set_text("Alert thresholds saved.")
            except ModuleError as error:
                self.alert_status.set_text(str(error))

        def _check_alerts(self, snapshot):
            config = getattr(self, "alert_config", {})
            if not config.get("enabled") or not shutil.which("notify-send"):
                return
            cpu = snapshot.get("cpu", {}).get("usage_percent")
            memory = snapshot.get("memory", {})
            memory_percent = (memory.get("used", 0) / memory.get("total", 1) * 100
                              if memory.get("total") else None)
            gpu_hotspot = max((item.get("hotspot_c") for item in snapshot.get("gpu", [])
                               if item.get("hotspot_c") is not None), default=None)
            disk_temperature = max((item.get("temperature_c") for item in snapshot.get("disk_io", [])
                                    if item.get("temperature_c") is not None), default=None)
            metrics = (
                ("cpu_percent", cpu, "CPU utilization"),
                ("memory_percent", memory_percent, "RAM utilization"),
                ("gpu_hotspot_c", gpu_hotspot, "GPU hotspot"),
                ("disk_temperature_c", disk_temperature, "Drive temperature"),
            )
            now = time.monotonic()
            cooldown = config.get("cooldown_seconds", 60)
            for key, value, label in metrics:
                if value is None or value < config.get(key, 100):
                    continue
                if now - self._alert_last_sent.get(key, -cooldown) < cooldown:
                    continue
                message = f"{label} reached {value:.1f} (limit {config[key]})."
                try:
                    subprocess.run(
                        ["notify-send", "--app-name=HyprDesk", "--urgency=critical",
                         "System resource alert", message],
                        capture_output=True, text=True, timeout=3, check=False,
                    )
                    self._alert_last_sent[key] = now
                    self.alert_status.set_text(message)
                except (OSError, subprocess.TimeoutExpired):
                    self.alert_status.set_text("Could not deliver a desktop notification.")

        def _build_widget_settings(self, Gtk):
            page = self._tab("Desktop Widget")
            self.widget_config = load_widget_config()
            self.widget_setting_controls = {}
            title = Gtk.Label(label="DESKTOP MONITOR WIDGET")
            title.set_xalign(0)
            title.get_style_context().add_class("hd-monitor-title")
            page.pack_start(title, False, False, 0)
            note = Gtk.Label(label="Configure the live Noctalia desktop widget here. Enable the HyprDesk plugin, then add “HyprDesk Monitor” from Noctalia → Desktop Widgets. Position and resize the tile in Noctalia; the controls below manage its content and density.")
            note.set_xalign(0)
            note.set_line_wrap(True)
            note.get_style_context().add_class("hd-muted")
            page.pack_start(note, False, False, 0)

            options_card = self._visual_card(Gtk, "VISIBLE RESOURCES", "Choose which telemetry groups appear on the desktop")
            options_grid = Gtk.Grid()
            options_grid.set_column_spacing(16)
            options_grid.set_row_spacing(8)
            toggles = (
                ("show_cpu", "CPU usage"),
                ("show_gpu", "GPU usage"),
                ("show_memory", "Memory pressure"),
                ("show_swap", "Swap usage"),
                ("show_storage", "Storage activity"),
                ("show_network", "Network throughput"),
                ("show_cpu_temperature", "CPU package temperature"),
                ("show_cpu_frequency", "CPU clock frequency"),
                ("show_gpu_edge", "GPU edge temperature"),
                ("show_gpu_hotspot", "GPU hotspot temperature"),
                ("show_disk_temperature", "Drive temperatures"),
                ("show_cores", "Per-core CPU activity"),
                ("show_vram", "GPU VRAM usage"),
                ("show_gpu_clocks", "GPU core / memory clocks"),
                ("show_gpu_fans", "GPU fan speed"),
                ("show_per_disk", "Per-drive details"),
                ("show_graphs", "Mini history graphs"),
            )
            for index, (key, label) in enumerate(toggles):
                control = Gtk.CheckButton(label=label)
                control.set_active(bool(self.widget_config.get(key, False)))
                control.connect("toggled", self._widget_toggle_changed, key)
                self.widget_setting_controls[key] = control
                options_grid.attach(control, index % 2, index // 2, 1, 1)
            options_card.pack_start(options_grid, False, False, 0)
            page.pack_start(options_card, False, False, 0)

            layout_card = self._visual_card(Gtk, "LAYOUT & PERFORMANCE", "Tune the widget's information density and sampling cost")
            layout_grid = Gtk.Grid()
            layout_grid.set_column_spacing(14)
            layout_grid.set_row_spacing(10)
            density_label = Gtk.Label(label="Layout density")
            density_label.set_xalign(0)
            density = Gtk.ComboBoxText()
            for value, label in (("compact", "Compact"), ("balanced", "Balanced"), ("detailed", "Detailed")):
                density.append(value, label)
            density.set_active_id(self.widget_config["density"])
            density.connect("changed", self._widget_choice_changed, "density")
            self.widget_setting_controls["density"] = density
            layout_label = Gtk.Label(label="Card arrangement")
            layout_label.set_xalign(0)
            layout_choice = Gtk.ComboBoxText()
            for value, label in (("stacked", "Single column"), ("two-column", "Two columns")):
                layout_choice.append(value, label)
            layout_choice.set_active_id(self.widget_config["layout"])
            layout_choice.connect("changed", self._widget_choice_changed, "layout")
            self.widget_setting_controls["layout"] = layout_choice
            interval_label = Gtk.Label(label="Refresh interval")
            interval_label.set_xalign(0)
            interval = Gtk.SpinButton.new_with_range(1, 10, 1)
            interval.set_value(self.widget_config["refresh_seconds"])
            interval.connect("value-changed", self._widget_number_changed, "refresh_seconds")
            self.widget_setting_controls["refresh_seconds"] = interval
            interval.set_tooltip_text("Sampling interval in seconds; higher values reduce background work")
            height_label = Gtk.Label(label="Graph height")
            height_label.set_xalign(0)
            graph_height = Gtk.SpinButton.new_with_range(32, 120, 4)
            graph_height.set_value(self.widget_config["graph_height"])
            graph_height.connect("value-changed", self._widget_number_changed, "graph_height")
            self.widget_setting_controls["graph_height"] = graph_height
            opacity_label = Gtk.Label(label="Background opacity")
            opacity_label.set_xalign(0)
            opacity = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 35, 100, 5)
            opacity.set_draw_value(True)
            opacity.set_value(self.widget_config["background_opacity"])
            opacity.connect("value-changed", self._widget_number_changed, "background_opacity")
            self.widget_setting_controls["background_opacity"] = opacity
            layout_grid.attach(density_label, 0, 0, 1, 1)
            layout_grid.attach(density, 1, 0, 1, 1)
            layout_grid.attach(layout_label, 0, 1, 1, 1)
            layout_grid.attach(layout_choice, 1, 1, 1, 1)
            layout_grid.attach(interval_label, 0, 2, 1, 1)
            layout_grid.attach(interval, 1, 2, 1, 1)
            layout_grid.attach(height_label, 0, 3, 1, 1)
            layout_grid.attach(graph_height, 1, 3, 1, 1)
            layout_grid.attach(opacity_label, 0, 4, 1, 1)
            layout_grid.attach(opacity, 1, 4, 1, 1)
            layout_card.pack_start(layout_grid, False, False, 0)
            page.pack_start(layout_card, False, False, 0)

            actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            reset = Gtk.Button(label="Restore defaults")
            reset.connect("clicked", self._reset_widget_settings)
            actions.pack_start(reset, False, False, 0)
            self.widget_settings_status = Gtk.Label(label="Settings are shared with the Noctalia desktop widget.")
            self.widget_settings_status.set_xalign(0)
            self.widget_settings_status.get_style_context().add_class("hd-muted")
            actions.pack_start(self.widget_settings_status, True, True, 0)
            page.pack_start(actions, False, False, 0)

        def _save_widget_settings(self):
            try:
                self.widget_config = save_widget_config(self.widget_config)
                self.widget_settings_status.set_text("Saved · Noctalia widget will use these settings on its next refresh")
            except (ModuleError, OSError, ValueError) as error:
                self.widget_settings_status.set_text(f"Could not save widget settings: {error}")

        def _widget_toggle_changed(self, control, key):
            self.widget_config[key] = control.get_active()
            self._save_widget_settings()

        def _widget_choice_changed(self, control, key):
            value = control.get_active_id()
            if value:
                self.widget_config[key] = value
                self._save_widget_settings()

        def _widget_number_changed(self, control, key):
            self.widget_config[key] = int(control.get_value())
            self._save_widget_settings()

        def _reset_widget_settings(self, *_args):
            self.widget_config = save_widget_config({})
            for key, control in self.widget_setting_controls.items():
                value = self.widget_config[key]
                if key == "density":
                    control.set_active_id(value)
                elif key in ("refresh_seconds", "graph_height"):
                    control.set_value(value)
                else:
                    control.set_active(value)
            self.widget_settings_status.set_text("Default widget settings restored and saved.")

        def _build_hardware(self, Gtk):
            page = self._tab("Hardware")
            self.hardware_grid = Gtk.Grid()
            self.hardware_grid.set_column_spacing(10)
            self.hardware_grid.set_row_spacing(10)
            self.hardware_grid.set_column_homogeneous(True)
            self.hardware_cards = {}
            definitions = (
                ("cpu", "PROCESSOR", "CPU model, topology and live per-core activity"),
                ("gpu", "GRAPHICS", "GPU utilization, clocks, VRAM, power and cooling"),
                ("memory", "MEMORY", "Physical memory and swap pressure"),
                ("storage", "STORAGE I/O", "Live throughput for detected block devices"),
                ("network", "NETWORK", "Interface throughput and transfer totals"),
            )
            for index, (key, title, subtitle) in enumerate(definitions):
                card = self._visual_card(Gtk, title, subtitle)
                body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
                card.pack_start(body, False, False, 0)
                self.hardware_cards[key] = {"card": card, "body": body, "values": {}}
                self.hardware_grid.attach(card, index % 2, index // 2, 1, 1)
            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scroll.add(self.hardware_grid)
            page.pack_start(scroll, True, True, 0)

        def _format_bytes(self, value):
            value = float(value)
            for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
                if value < 1024 or unit == "TiB":
                    return f"{value:.1f} {unit}"
                value /= 1024
            return f"{value:.1f} TiB"

        def _format_byte_cell(self, _column, renderer, model, iterator, index):
            renderer.set_property("text", self._format_bytes(model.get_value(iterator, index)))

        def _filter_processes(self):
            query = self.process_search.get_text().casefold().strip() if hasattr(self, "process_search") else ""
            self.process_store.clear()
            for item in getattr(self, "process_rows", []):
                haystack = f'{item["pid"]} {item["name"]} {item["command"]} {item["cmdline"]}'.casefold()
                if query and query not in haystack:
                    continue
                self.process_store.append((item["pid"], item["icon"], item["name"], item.get("cpu_percent", 0.0),
                    item["memory_bytes"]/1024**2, item["state"], item["cmdline"],
                    item["read_bytes"]//1048576, item["write_bytes"]//1048576, item["fd_count"], item["ppid"]))

        def _rates(self, snapshot):
            now = time.monotonic()
            previous = self._previous
            elapsed = max(0.001, now - self._last_time)
            clock = os.sysconf("SC_CLK_TCK")
            cores = max(1, snapshot["cpu"].get("logical_cores", 1))
            if previous:
                total_delta = snapshot["cpu"]["total_ticks"] - previous["cpu"]["total_ticks"]
                idle_delta = snapshot["cpu"]["idle_ticks"] - previous["cpu"]["idle_ticks"]
                busy_delta = max(0, total_delta - idle_delta)
                snapshot["cpu"]["usage_percent"] = round(100 * busy_delta / total_delta, 1) if total_delta > 0 else 0.0
                old_cores = {x["core"]: x for x in previous["cpu"]["cores"]}
                for core in snapshot["cpu"]["cores"]:
                    old_core = old_cores.get(core["core"])
                    if old_core:
                        delta_total = core["total_ticks"] - old_core["total_ticks"]
                        delta_idle = core["idle_ticks"] - old_core["idle_ticks"]
                        core["usage_percent"] = round(100 * max(0, delta_total - delta_idle) / delta_total, 1) if delta_total > 0 else 0.0
            else:
                snapshot["cpu"]["usage_percent"] = None
                for core in snapshot["cpu"]["cores"]:
                    core["usage_percent"] = None
            prior = {x["pid"]: x for x in previous["processes"]} if previous else {}
            for item in snapshot["processes"]:
                old = prior.get(item["pid"])
                delta = item["cpu_ticks"] - old["cpu_ticks"] if old else 0
                item["cpu_percent"] = max(0.0, delta / clock / elapsed / cores * 100)
            snapshot["processes"].sort(key=lambda item: item["cpu_percent"], reverse=True)
            net_old = {x["interface"]: x for x in previous["network"]} if previous else {}
            for item in snapshot["network"]:
                old = net_old.get(item["interface"], {})
                item["rx_rate"] = max(0, item["rx_bytes"] - old.get("rx_bytes", item["rx_bytes"])) / elapsed
                item["tx_rate"] = max(0, item["tx_bytes"] - old.get("tx_bytes", item["tx_bytes"])) / elapsed
            disk_old = {x["device"]: x for x in previous["disk_io"]} if previous else {}
            for item in snapshot["disk_io"]:
                old = disk_old.get(item["device"], {})
                item["read_rate"] = max(0, item["read_sectors"] - old.get("read_sectors", item["read_sectors"])) * 512 / elapsed
                item["write_rate"] = max(0, item["write_sectors"] - old.get("write_sectors", item["write_sectors"])) * 512 / elapsed
            self._previous, self._last_time = snapshot, now

        def refresh(self):
            try:
                snapshot = collect_snapshot()
                self._rates(snapshot)
                self.snapshot = snapshot
                self.process_rows = snapshot["processes"]
                cpu = snapshot["cpu"]
                memory = snapshot["memory"]
                gpu = snapshot["gpu"]
                cpu_value = cpu.get("usage_percent")
                mem_pct = memory["used"] / memory["total"] * 100 if memory["total"] else 0
                gpu_load = gpu[0].get("busy_percent") if gpu else None
                gpu_edge = max((item.get("temperature_c") for item in gpu if item.get("temperature_c") is not None), default=None)
                gpu_hotspot = max((item.get("hotspot_c") for item in gpu if item.get("hotspot_c") is not None), default=None)
                cpu_temp = cpu.get("temperature_c")
                disk_temp_values = [item.get("temperature_c") for item in snapshot["disk_io"] if item.get("temperature_c") is not None]
                disk_temp = max(disk_temp_values, default=None)
                rx_rate = sum(item.get("rx_rate",0) for item in snapshot["network"]) / 1024**2
                tx_rate = sum(item.get("tx_rate", 0) for item in snapshot["network"]) / 1024**2
                disk_read = sum(item.get("read_rate", 0) for item in snapshot["disk_io"]) / 1024**2
                disk_write = sum(item.get("write_rate", 0) for item in snapshot["disk_io"]) / 1024**2
                chart_values = {
                    "cpu": (f'{cpu_value:.1f}% · {cpu_temp:.1f}°C' if cpu_value is not None and cpu_temp is not None else
                            f'{cpu_value:.1f}%' if cpu_value is not None else "—"),
                    "memory": f'{mem_pct:.1f}%',
                    "gpu": (f'{gpu_load:.0f}% · E {gpu_edge:.0f}° · H {gpu_hotspot:.0f}°' if gpu_load is not None and gpu_edge is not None and gpu_hotspot is not None else
                            f'{gpu_load:.0f}% · {gpu_hotspot if gpu_hotspot is not None else gpu_edge:.1f}°C' if gpu_load is not None and (gpu_hotspot is not None or gpu_edge is not None) else
                            f'{gpu_load:.0f}%' if gpu_load is not None else "—"),
                    "disk_temp": f'{disk_temp:.1f}°C · {len(disk_temp_values)} drive(s)' if disk_temp is not None else "Not exposed",
                    "network": f'{rx_rate:.2f} MiB/s',
                    "network_tx": f'{tx_rate:.2f} MiB/s',
                    "disk_read": f'{disk_read:.2f} MiB/s',
                    "disk_write": f'{disk_write:.2f} MiB/s',
                }
                self._history["cpu"].append(cpu_value)
                self._history["cpu_temp"].append(cpu_temp)
                self._history["memory"].append(mem_pct)
                self._history["gpu"].append(gpu_load)
                self._history["gpu_edge"].append(gpu_edge)
                self._history["gpu_hotspot"].append(gpu_hotspot)
                self._history["disk_temp"].append(disk_temp)
                self._history["network"].append(rx_rate)
                self._history["network_tx"].append(tx_rate)
                self._history["disk_read"].append(disk_read)
                self._history["disk_write"].append(disk_write)
                for key, value in chart_values.items():
                    self._metric_charts[key]["value"].set_text(value)
                    self._metric_charts[key]["drawing"].queue_draw()
                memory_summary = self._metric_charts["memory"].get("summary")
                if memory_summary is not None:
                    memory_summary.set_text(
                        f'Used {self._format_bytes(memory["used"])}  ·  Available {self._format_bytes(memory["available"])}  ·  Total {self._format_bytes(memory["total"])}'
                    )
                self.main_chart_value.set_text(chart_values.get(self._main_metric, "—"))
                self.main_chart_legend.set_markup(self._legend_markup(self._main_metric))
                self.main_chart.queue_draw()
                self.overview_status.set_text(
                    f'{len(self.process_rows)} processes · {len(snapshot["network"])} interfaces · '
                    f'{len(snapshot["disk_io"])} storage devices · Updated {time.strftime("%H:%M:%S")}'
                )
                for values in self._history.values():
                    del values[:-60]
                self._update_app_rows()
                self._update_services(snapshot)
                self._filter_processes()
                self._update_hardware(snapshot)
                self._check_alerts(snapshot)
                self.status.set_text(f'{len(self.process_rows)} user processes · refreshed at {time.strftime("%H:%M:%S")} · 2s sampling')
            except (ModuleError, OSError, KeyError, ValueError) as error:
                self.status.set_text(f"Telemetry error: {error}")
            return True

        def _set_card(self, key, value, detail, percent):
            label, note, level = self.cards[key]
            label.set_text(value)
            note.set_text(detail)
            level.set_value(max(0, min(100, percent)))

        def _chart_color(self, key):
            return {
                "cpu": (0.35, 0.78, 0.61),
                "memory": (0.88, 0.72, 0.25),
                "gpu": (0.62, 0.55, 0.96),
                "temperature": (0.96, 0.48, 0.35),
                "disk_temp": (0.88, 0.61, 0.95),
                "network": (0.32, 0.72, 0.91),
                "network_tx": (0.32, 0.82, 0.75),
                "disk_read": (0.78, 0.62, 0.92),
                "disk_write": (0.94, 0.62, 0.36),
            }.get(key, (0.42, 0.72, 0.86))

        def _plot_series(self, cr, values, width, height, maximum, color, line_width=1.8, fill=False):
            if len(values) < 2:
                return
            red, green, blue = color
            points = []
            for index, value in enumerate(values):
                if value is None:
                    points.append(None)
                    continue
                x = 2 + (width - 4) * index / max(1, len(values) - 1)
                y = height - 3 - (height - 7) * max(0, min(maximum, value)) / maximum
                points.append((x, y))
            valid = [point for point in points if point is not None]
            if len(valid) < 2:
                return
            if fill and all(point is not None for point in points):
                cr.set_source_rgba(red, green, blue, 0.10)
                cr.move_to(points[0][0], height)
                for x, y in points:
                    cr.line_to(x, y)
                cr.line_to(points[-1][0], height)
                cr.close_path()
                cr.fill()
            cr.set_source_rgba(red, green, blue, 0.98)
            cr.set_line_width(line_width)
            cr.set_line_join(1)
            previous = None
            for point in points:
                if point is None:
                    previous = None
                    continue
                if previous is None:
                    cr.move_to(*point)
                else:
                    cr.line_to(*point)
                previous = point
            cr.stroke()
            cr.set_source_rgb(red, green, blue)
            cr.arc(valid[-1][0], valid[-1][1], max(1.8, line_width + 0.4), 0, 6.28318)
            cr.fill()

        def _temperature_series(self, key):
            if key == "cpu":
                return [("CPU package", self._history.get("cpu_temp", []), (0.94, 0.68, 0.28))]
            if key == "gpu":
                return [
                    ("GPU edge", self._history.get("gpu_edge", []), (0.96, 0.69, 0.30)),
                    ("GPU hotspot", self._history.get("gpu_hotspot", []), (0.96, 0.39, 0.34)),
                ]
            if key in ("disk_read", "disk_write"):
                return [("Drive temperature", self._history.get("disk_temp", []), (0.88, 0.61, 0.95))]
            return []

        def _draw_chart(self, widget, cr, key):
            values = self._history.get(key, [])
            width, height = widget.get_allocated_width(), widget.get_allocated_height()
            if width < 4 or height < 4:
                return False
            cr.set_line_width(1)
            cr.set_source_rgba(0.65, 0.72, 0.76, 0.12)
            for fraction in (0.25, 0.5, 0.75):
                y = height * fraction
                cr.move_to(0, y)
                cr.line_to(width, y)
            cr.stroke()
            if not values:
                return False
            if key == "disk_temp":
                self._plot_series(cr, values, width, height, 110.0, (0.88, 0.61, 0.95), 1.8, True)
            else:
                maximum = 100.0 if key in ("cpu", "memory", "gpu") else max(
                    1.0, max((value for value in values if value is not None), default=1.0) * 1.18
                )
                self._plot_series(cr, values, width, height, maximum, self._chart_color(key), 1.8, True)
                for _label, temperature_values, color in self._temperature_series(key):
                    self._plot_series(cr, temperature_values, width, height, 110.0, color, 1.5)
            return False

        def _draw_main_chart(self, widget, cr):
            key = self._main_metric
            values = self._history.get(key, [])
            width, height = widget.get_allocated_width(), widget.get_allocated_height()
            if width < 8 or height < 8:
                return False
            left, right, top, bottom = 42, width - 38, 12, height - 24
            plot_width, plot_height = max(1, right - left), max(1, bottom - top)
            if key == "disk_temp":
                maximum = 110.0
            elif key in ("cpu", "memory", "gpu"):
                maximum = 100.0
            else:
                maximum = max(1.0, max((value for value in values if value is not None), default=1.0) * 1.2)
            cr.set_line_width(1)
            cr.set_source_rgba(0.68, 0.74, 0.78, 0.14)
            cr.select_font_face("Sans", 0, 0)
            cr.set_font_size(9)
            for tick in range(5):
                fraction = tick / 4
                y = bottom - plot_height * fraction
                cr.move_to(left, y)
                cr.line_to(right, y)
                cr.stroke()
                cr.set_source_rgba(0.68, 0.74, 0.78, 0.68)
                cr.move_to(2, y + 3)
                cr.show_text(f"{maximum * fraction:.0f}")
                cr.set_source_rgba(0.68, 0.74, 0.78, 0.14)
                if key != "disk_temp" and self._temperature_series(key):
                    cr.set_source_rgba(0.94, 0.68, 0.28, 0.68)
                    cr.move_to(right + 5, y + 3)
                    cr.show_text(f"{110 * fraction:.0f}°")
                    cr.set_source_rgba(0.68, 0.74, 0.78, 0.14)
            if len(values) < 2:
                cr.set_source_rgba(0.68, 0.74, 0.78, 0.7)
                cr.move_to(left + 8, top + 18)
                cr.show_text("Collecting live samples…")
                return False

            def draw(values_to_plot, scale, color, line_width=2.4, fill=False):
                red, green, blue = color
                points = []
                for index, value in enumerate(values_to_plot):
                    if value is None:
                        points.append(None)
                        continue
                    x = left + plot_width * index / max(1, len(values_to_plot) - 1)
                    y = bottom - plot_height * max(0, min(scale, value)) / scale
                    points.append((x, y))
                valid = [point for point in points if point is not None]
                if len(valid) < 2:
                    return
                if fill and all(point is not None for point in points):
                    cr.set_source_rgba(red, green, blue, 0.14)
                    cr.move_to(points[0][0], bottom)
                    for point in points:
                        cr.line_to(*point)
                    cr.line_to(points[-1][0], bottom)
                    cr.close_path()
                    cr.fill()
                cr.set_source_rgb(red, green, blue)
                cr.set_line_width(line_width)
                cr.set_line_join(1)
                previous = None
                for point in points:
                    if point is None:
                        previous = None
                        continue
                    if previous is None:
                        cr.move_to(*point)
                    else:
                        cr.line_to(*point)
                    previous = point
                cr.stroke()
                cr.arc(valid[-1][0], valid[-1][1], 3.0, 0, 6.28318)
                cr.fill()

            if key == "disk_temp":
                draw(values, 110.0, (0.88, 0.61, 0.95), 2.4, True)
            else:
                draw(values, maximum, self._chart_color(key), 2.4, True)
                for _label, temperature_values, color in self._temperature_series(key):
                    draw(temperature_values, 110.0, color, 2.0)
            return False

        def _legend_markup(self, key):
            def hex_color(color):
                return "#{:02X}{:02X}{:02X}".format(*(round(max(0, min(1, channel)) * 255) for channel in color))
            if key == "disk_temp":
                items = [("Drive temperature", self._chart_color("disk_temp"))]
            else:
                base_names = {
                    "cpu": "CPU load", "memory": "RAM used", "gpu": "GPU load",
                    "network": "Download", "network_tx": "Upload",
                    "disk_read": "Disk read", "disk_write": "Disk write",
                }
                items = [(base_names.get(key, "Usage"), self._chart_color(key))]
                items.extend((label, color) for label, values, color in self._temperature_series(key)
                             if any(value is not None for value in values))
            return "     ".join(
                f'<span foreground="{hex_color(color)}">●</span> {label}' for label, color in items
            )

        def _select_metric(self, key):
            self._main_metric = key
            label = self._metric_meta[key][0]
            self.main_chart_title.set_text(label)
            self.main_chart.queue_draw()
            for metric, data in self._metric_charts.items():
                context = data["tile"].get_style_context()
                if metric == key:
                    context.add_class("hd-monitor-selected")
                else:
                    context.remove_class("hd-monitor-selected")

        def _show_metric_detail(self, key):
            snapshot = getattr(self, "snapshot", {})
            cpu = snapshot.get("cpu", {})
            memory = snapshot.get("memory", {})
            gpu = snapshot.get("gpu", [])
            network = snapshot.get("network", [])
            if key == "cpu":
                detail = f'CPU {cpu.get("model","Unknown")} · Total {cpu.get("usage_percent","—")}%\n' + "\n".join(
                    f'{core["core"]}: {core.get("usage_percent","—")}%'
                    for core in cpu.get("cores", []))
            elif key == "memory":
                detail = f'RAM used {self._format_bytes(memory.get("used",0))} / {self._format_bytes(memory.get("total",0))}\nAvailable {self._format_bytes(memory.get("available",0))} · Cached {self._format_bytes(memory.get("cached",0))} · Swap {self._format_bytes(memory.get("swap_used",0))}'
            elif key == "gpu":
                detail = "\n".join(f'{item["device"]}: {item.get("busy_percent","—")}% · VRAM {item.get("vram_used_mb","—")}/{item.get("vram_total_mb","—")} MiB · {item.get("power_w","—")} W · {item.get("sclk_mhz","—")} MHz core'
                    for item in gpu) or "GPU utilization is not exposed by the current driver."
            elif key == "temperature":
                detail = "\n".join(f'{item["device"]}: edge {item.get("temperature_c","—")}°C · hotspot {item.get("hotspot_c","—")}°C · memory {item.get("memory_temperature_c","—")}°C'
                    for item in gpu) or "GPU temperature sensors are not exposed."
            elif key in ("network", "network_tx"):
                detail = "\n".join(f'{item["interface"]}: RX {self._format_bytes(item.get("rx_rate",0))}/s · TX {self._format_bytes(item.get("tx_rate",0))}/s'
                    for item in network) or "No network interfaces reported."
            else:
                field = "read_rate" if key == "disk_read" else "write_rate"
                detail = "\n".join(f'{item["device"]}: {self._format_bytes(item.get(field, 0))}/s'
                    for item in snapshot.get("disk_io", [])[:20]) or "No disk I/O devices reported."
            dialog = Gtk.MessageDialog(
                transient_for=self.get_toplevel(),
                flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.INFO,
                buttons=Gtk.ButtonsType.CLOSE,
                text="Live metric details",
            )
            dialog.format_secondary_text(detail)
            dialog.run()
            dialog.destroy()

        def _spark(self, values):
            chars = "▁▂▃▄▅▆▇█"
            maximum = max((abs(float(value)) for value in values), default=0.0) or 1.0
            return "".join(chars[min(7, int(max(0.0, float(value)) / maximum * 7.99))] for value in values) or "—"

        def _update_app_rows(self):
            groups = {}
            for item in self.process_rows:
                key = (item["name"], item["icon"], item["desktop_file"])
                group = groups.setdefault(key, {"items": [], "cpu": 0.0, "memory": 0, "read": 0, "write": 0})
                group["items"].append(item)
                group["cpu"] += item.get("cpu_percent", 0)
                group["memory"] += item["memory_bytes"]
                group["read"] += item["read_bytes"]
                group["write"] += item["write_bytes"]
            self.app_store.clear()
            query = self.app_search.get_text().casefold().strip()
            visible = {}
            for key, group in sorted(groups.items(), key=lambda x:x[1]["memory"], reverse=True):
                name, icon, desktop = key
                if query and query not in name.casefold() and query not in desktop.casefold() and not any(query in p["cmdline"].casefold() for p in group["items"]):
                    continue
                parent = self.app_store.append(None, (group["items"][0]["pid"], icon, name, group["cpu"],
                    group["memory"], f'{len(group["items"])} process(es)', "—",
                    group["read"], group["write"], len(group["items"]), 0))
                visible[name] = group
                for process in sorted(group["items"], key=lambda p:p.get("cpu_percent",0), reverse=True):
                    self.app_store.append(parent, (process["pid"], process["icon"], f'{process["command"]} · PID {process["pid"]}',
                        process.get("cpu_percent",0), process["memory_bytes"], process["state"], "—",
                        process["read_bytes"], process["write_bytes"], process["fd_count"], process["ppid"]))
            self._app_groups = groups
            self._visible_app_groups = visible

        def _set_visual_value(self, Gtk, card_key, label, value):
            card = self.hardware_cards[card_key]
            widget = card["values"].get(label)
            if widget is None:
                widget = self._value_row(Gtk, card["body"], label)
                card["values"][label] = widget
            widget.set_text(str(value))

        def _update_hardware(self, snapshot):
            cpu = snapshot["cpu"]
            memory = snapshot["memory"]
            gpu_items = snapshot["gpu"]
            cpu_card = self.hardware_cards["cpu"]
            for key in list(cpu_card["values"]):
                if key.startswith("core-row:"):
                    cpu_card["values"][key].destroy()
                    del cpu_card["values"][key]
                elif key.startswith("core:"):
                    del cpu_card["values"][key]
            self._set_visual_value(Gtk, "cpu", "Processor", cpu.get("model") or "Unknown CPU")
            self._set_visual_value(Gtk, "cpu", "Logical cores", cpu.get("logical_cores", "—"))
            frequencies = cpu.get("frequencies_mhz", [])
            self._set_visual_value(Gtk, "cpu", "Clock", (f'{sum(frequencies)/len(frequencies):.0f} MHz average' if frequencies else "Not exposed"))
            self._set_visual_value(Gtk, "cpu", "Package temperature", f'{cpu["temperature_c"]:.1f} °C' if cpu.get("temperature_c") is not None else "Not exposed")
            for core in cpu.get("cores", []):
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                name = Gtk.Label(label=str(core["core"]))
                name.set_width_chars(5)
                name.set_xalign(0)
                bar = Gtk.LevelBar()
                bar.set_min_value(0)
                bar.set_max_value(100)
                usage = core.get("usage_percent")
                bar.set_value(max(0, min(100, usage or 0)))
                value = Gtk.Label(label=f"{usage:.0f}%" if usage is not None else "—")
                value.set_width_chars(5)
                row.pack_start(name, False, False, 0)
                row.pack_start(bar, True, True, 0)
                row.pack_end(value, False, False, 0)
                cpu_card["body"].pack_start(row, False, False, 0)
                cpu_card["values"][f'core:{core["core"]}'] = value
                cpu_card["values"][f'core-row:{core["core"]}'] = row

            gpu_card = self.hardware_cards["gpu"]
            for key in list(gpu_card["values"]):
                gpu_card["values"][key].get_parent().destroy()
                del gpu_card["values"][key]
            if gpu_items:
                for index, item in enumerate(gpu_items):
                    prefix = f'GPU {index + 1}'
                    self._set_visual_value(Gtk, "gpu", prefix, item.get("device", "Unknown GPU"))
                    for label, value in (
                        ("Load", f'{item.get("busy_percent", "—")}%'),
                        ("Edge / hotspot", f'{item.get("temperature_c") if item.get("temperature_c") is not None else "—"} / {item.get("hotspot_c") if item.get("hotspot_c") is not None else "—"} °C'),
                        ("VRAM", f'{item.get("vram_used_mb", "—")} / {item.get("vram_total_mb", "—")} MiB'),
                        ("Core / memory clock", f'{item.get("sclk_mhz", "—")} / {item.get("mclk_mhz", "—")} MHz'),
                        ("Board power", f'{item.get("power_w", "—")} W'),
                        ("Cooling", ", ".join(f'{fan["label"]} {fan["rpm"]} RPM' for fan in item.get("fans", [])) or "Not exposed"),
                    ):
                        self._set_visual_value(Gtk, "gpu", f'{prefix} · {label}', value)
            else:
                self._set_visual_value(Gtk, "gpu", "GPU telemetry", "No supported GPU telemetry exposed")

            mem_pct = memory["used"] / memory["total"] * 100 if memory.get("total") else 0
            self._set_visual_value(Gtk, "memory", "Used", f'{self._format_bytes(memory["used"])} · {mem_pct:.1f}%')
            self._set_visual_value(Gtk, "memory", "Available", self._format_bytes(memory["available"]))
            self._set_visual_value(Gtk, "memory", "Cached", self._format_bytes(memory["cached"]))
            self._set_visual_value(Gtk, "memory", "Total", self._format_bytes(memory["total"]))
            self._set_visual_value(Gtk, "memory", "Swap", f'{self._format_bytes(memory["swap_used"])} / {self._format_bytes(memory["swap_total"])}')

            storage_card = self.hardware_cards["storage"]
            for key in list(storage_card["values"]):
                storage_card["values"][key].get_parent().destroy()
                del storage_card["values"][key]
            if snapshot["disk_io"]:
                for item in snapshot["disk_io"][:16]:
                    temperature = f' · {item["temperature_c"]:.1f} °C' if item.get("temperature_c") is not None else " · temperature not exposed"
                    self._set_visual_value(Gtk, "storage", item["device"],
                        f'↓ {self._format_bytes(item["read_rate"])}/s   ↑ {self._format_bytes(item["write_rate"])}/s{temperature}')
            else:
                self._set_visual_value(Gtk, "storage", "Disk I/O", "No active block-device counters")

            network_card = self.hardware_cards["network"]
            for key in list(network_card["values"]):
                network_card["values"][key].get_parent().destroy()
                del network_card["values"][key]
            if snapshot["network"]:
                for item in snapshot["network"]:
                    self._set_visual_value(Gtk, "network", item["interface"],
                        f'↓ {self._format_bytes(item["rx_rate"])}/s   ↑ {self._format_bytes(item["tx_rate"])}/s')
                    self._set_visual_value(Gtk, "network", f'{item["interface"]} totals',
                        f'RX {self._format_bytes(item["rx_bytes"])} · TX {self._format_bytes(item["tx_bytes"])}')
            else:
                self._set_visual_value(Gtk, "network", "Network", "No interfaces reported")

            sensors = []
            for item in snapshot["sensors"]:
                sensors.append((item["chip"], item["label"], item.get("temperature_c"), item.get("fan_rpm"), ""))
            for gpu_item in gpu_items:
                for sensor in gpu_item.get("thermal_sensors", []):
                    sensors.append((gpu_item["device"], sensor["label"], sensor.get("temperature_c"), None, "GPU"))
                for fan in gpu_item.get("fans", []):
                    sensors.append((gpu_item["device"], fan["label"], None, fan.get("rpm"), "GPU fan"))
                if "power_w" in gpu_item:
                    sensors.append((gpu_item["device"], "Board power", None, None, f'{gpu_item["power_w"]:.1f} W'))

            active_keys = set()
            for chip, label, temperature, fan_rpm, extra in sensors:
                key = (chip, label)
                active_keys.add(key)
                entry = self.thermal_cards.get(key)
                if entry is None:
                    card = self._visual_card(Gtk, label, chip)
                    value = Gtk.Label(label="—")
                    value.set_xalign(0)
                    value.get_style_context().add_class("hd-metric")
                    card.pack_start(value, False, False, 0)
                    bar = Gtk.LevelBar()
                    bar.set_min_value(0)
                    bar.set_max_value(110)
                    card.pack_start(bar, False, False, 0)
                    self.thermal_grid.add(card)
                    entry = {"card": card, "value": value, "bar": bar}
                    self.thermal_cards[key] = entry
                if temperature is not None:
                    entry["value"].set_text(f'{temperature:.1f} °C')
                    entry["bar"].set_value(max(0, min(110, temperature)))
                    entry["bar"].show()
                elif fan_rpm is not None:
                    entry["value"].set_text(f'{fan_rpm:.0f} RPM')
                    entry["bar"].hide()
                else:
                    entry["value"].set_text(extra or "Telemetry available")
                    entry["bar"].hide()
                entry["card"].show_all()
                if temperature is None and fan_rpm is None:
                    entry["bar"].hide()
            for key in list(self.thermal_cards):
                if key not in active_keys:
                    self.thermal_cards[key]["card"].destroy()
                    del self.thermal_cards[key]
            self.thermal_summary.set_text(
                f'{sum(1 for item in sensors if item[2] is not None)} temperature channels · '
                f'{sum(1 for item in sensors if item[3] is not None)} fan channels · '
                f'{len(sensors)} total hardware telemetry points. Missing channels are not estimated.')
            self.thermal_grid.show_all()

        def process_selected(self, selection):
            model, iterator = selection.get_selected()
            if iterator is None:
                return
            pid = model.get_value(iterator, 0)
            item = next((x for x in self.process_rows if x["pid"] == pid), None)
            if item:
                self.process_detail.set_text(
                    f'{item["name"]} · PID {pid} · PPID {item["ppid"]} · state {item["state"]} · '
                    f'{item["threads"]} threads · priority {item["priority"]} · nice {item["nice"]} · '
                    f'RAM {self._format_bytes(item["memory_bytes"])} · open FDs {item["fd_count"]}\n'
                    f'Executable: {item["executable"] or "unavailable"}\n'
                    f'Arguments: {item["cmdline"]}\n'
                    f'Disk I/O counters: read {self._format_bytes(item["read_bytes"])} · '
                    f'write {self._format_bytes(item["write_bytes"])}')
                self.end_button.set_sensitive(pid > 1 and pid != os.getpid())

        def app_selected(self, selection):
            model, iterator = selection.get_selected()
            if iterator is None:
                self.app_detail.set_text("Select an application to inspect its process group.")
                return
            name = model.get_value(iterator, 2)
            group = next((value for key, value in self._app_groups.items() if key[0] == name), None)
            if not group:
                return
            pids = ", ".join(str(item["pid"]) for item in group["items"][:20])
            desktop = group["items"][0]["desktop_file"] or "No matching .desktop launcher"
            self.app_detail.set_text(
                f'{name} · {len(group["items"])} process(es) · '
                f'{group["cpu"]:.1f}% CPU · {self._format_bytes(group["memory"])} RAM\n'
                f'PIDs: {pids}\nLauncher: {desktop}\n'
                f'Disk I/O: read {self._format_bytes(group["read"])} · write {self._format_bytes(group["write"])}')

        def open_app_processes(self, tree, path, _column):
            # Each application row owns its own disclosure state; there is no
            # parent expander that can collapse the complete application list.
            if tree.row_expanded(path):
                tree.collapse_row(path)
            else:
                tree.expand_row(path, False)

        def end_selected(self, *_):
            model, selected = self.process_tree.get_selection().get_selected()
            if selected is None:
                self.status.set_text("Select a process first.")
                return
            pid = int(model.get_value(selected, 0))
            try:
                self.status.set_text(terminate_process(pid))
                GLib.timeout_add(700, self.refresh)
            except ModuleError as error:
                self.status.set_text(str(error))

    return ActivityPage()

def create_audio_network_page(Gtk, Gdk, GLib):
    from system_io import (
        audio_status, set_audio_volume, toggle_audio_mute,
        network_status, set_wifi_enabled, bluetooth_status, set_bluetooth_enabled,
    )

    class AudioNetworkPage(Gtk.Box):
        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=14)
            self.set_border_width(12)
            self._updating = False

            audio_title = Gtk.Label()
            audio_title.set_markup("<b>Audio</b>")
            audio_title.set_xalign(0)
            self.pack_start(audio_title, False, False, 0)
            self.audio_status = Gtk.Label(label="Audio status not loaded")
            self.audio_status.set_xalign(0)
            self.pack_start(self.audio_status, False, False, 0)
            self.volume = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 150, 1)
            self.volume.set_draw_value(True)
            self.volume.set_digits(0)
            self.pack_start(self.volume, False, False, 0)
            audio_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            apply_volume = Gtk.Button(label="Apply volume")
            apply_volume.connect("clicked", self.apply_volume)
            self.mute = Gtk.Button(label="Mute / Unmute")
            self.mute.connect("clicked", self.toggle_mute)
            audio_actions.pack_start(apply_volume, False, False, 0)
            audio_actions.pack_start(self.mute, False, False, 0)
            self.pack_start(audio_actions, False, False, 0)

            separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
            self.pack_start(separator, False, False, 4)
            network_title = Gtk.Label()
            network_title.set_markup("<b>Network</b>")
            network_title.set_xalign(0)
            self.pack_start(network_title, False, False, 0)
            self.wifi_switch = Gtk.Switch()
            self.wifi_switch.connect("notify::active", self.wifi_changed)
            wifi_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            wifi_row.pack_start(Gtk.Label(label="Wi-Fi radio"), False, False, 0)
            wifi_row.pack_end(self.wifi_switch, False, False, 0)
            self.pack_start(wifi_row, False, False, 0)
            self.network_status_label = Gtk.Label(label="Network devices not loaded")
            self.network_status_label.set_xalign(0)
            self.network_status_label.set_selectable(True)
            self.network_status_label.set_line_wrap(True)
            self.pack_start(self.network_status_label, False, False, 0)

            separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
            self.pack_start(separator, False, False, 4)
            bluetooth_title = Gtk.Label()
            bluetooth_title.set_markup("<b>Bluetooth</b>")
            bluetooth_title.set_xalign(0)
            self.pack_start(bluetooth_title, False, False, 0)
            self.bluetooth_switch = Gtk.Switch()
            self.bluetooth_switch.connect("notify::active", self.bluetooth_changed)
            bluetooth_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            bluetooth_row.pack_start(Gtk.Label(label="Bluetooth power"), False, False, 0)
            bluetooth_row.pack_end(self.bluetooth_switch, False, False, 0)
            self.pack_start(bluetooth_row, False, False, 0)
            self.bluetooth_status_label = Gtk.Label(label="Bluetooth status not loaded")
            self.bluetooth_status_label.set_xalign(0)
            self.bluetooth_status_label.set_line_wrap(True)
            self.pack_start(self.bluetooth_status_label, False, False, 0)

            footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.status = Gtk.Label(label="Controls use PipeWire/wpctl, NetworkManager/nmcli and BlueZ/bluetoothctl when available.")
            self.status.set_xalign(0)
            self.status.set_line_wrap(True)
            footer.pack_start(self.status, True, True, 0)
            refresh = Gtk.Button(label="Refresh")
            refresh.connect("clicked", lambda *_: self.refresh())
            footer.pack_end(refresh, False, False, 0)
            self.pack_start(footer, False, False, 0)

        def error(self, heading, error):
            self.status.set_text(f"{heading}: {error}")

        def refresh(self):
            self._updating = True
            try:
                audio = audio_status()
                self.volume.set_value(audio["volume"])
                self.audio_status.set_text(
                    f"Default output volume: {audio['volume']}%  ·  {'Muted' if audio['muted'] else 'Unmuted'}"
                )
                self.mute.set_label("Unmute" if audio["muted"] else "Mute")
            except ModuleError as error:
                self.audio_status.set_text(str(error))
            try:
                network = network_status()
                self.wifi_switch.set_active(network["wifi_enabled"])
                self.network_status_label.set_text(
                    "Network devices (DEVICE : TYPE : STATE : CONNECTION)\n" + "\n".join(network["devices"])
                )
            except ModuleError as error:
                self.network_status_label.set_text(str(error))
            try:
                bluetooth = bluetooth_status()
                self.bluetooth_switch.set_active(bluetooth["powered"])
                self.bluetooth_status_label.set_text(
                    "Bluetooth controller: " + ("Powered on" if bluetooth["powered"] else "Powered off")
                )
            except ModuleError as error:
                self.bluetooth_status_label.set_text(str(error))
            self._updating = False
            return False

        def apply_volume(self, _button):
            try:
                set_audio_volume(int(self.volume.get_value()))
                self.refresh()
            except ModuleError as error:
                self.error("Could not change audio volume", error)

        def toggle_mute(self, _button):
            try:
                toggle_audio_mute()
                self.refresh()
            except ModuleError as error:
                self.error("Could not change mute state", error)

        def wifi_changed(self, widget, _property):
            if self._updating:
                return
            try:
                set_wifi_enabled(widget.get_active())
                self.refresh()
            except ModuleError as error:
                self.error("Could not change Wi-Fi state", error)
                self.refresh()

        def bluetooth_changed(self, widget, _property):
            if self._updating:
                return
            try:
                set_bluetooth_enabled(widget.get_active())
                self.refresh()
            except ModuleError as error:
                self.error("Could not change Bluetooth state", error)
                self.refresh()

    return AudioNetworkPage()


def create_power_page(Gtk, Gdk, GLib):
    from power_controls import (
        battery_status, power_profile_status, set_power_profile,
        idle_service_status, set_idle_service, lock_session, suspend_session,
    )

    class PowerPage(Gtk.Box):
        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=14)
            self.set_border_width(12)
            self._updating = False

            battery_title = Gtk.Label()
            battery_title.set_markup("<b>Battery &amp; Power</b>")
            battery_title.set_xalign(0)
            self.pack_start(battery_title, False, False, 0)
            self.battery_label = Gtk.Label(label="Battery information not loaded")
            self.battery_label.set_xalign(0)
            self.battery_label.set_line_wrap(True)
            self.pack_start(self.battery_label, False, False, 0)

            profile_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            profile_row.pack_start(Gtk.Label(label="Power profile"), False, False, 0)
            self.profile = Gtk.ComboBoxText()
            for value, label in (
                ("power-saver", "Power saver"),
                ("balanced", "Balanced"),
                ("performance", "Performance"),
            ):
                self.profile.append(value, label)
            profile_row.pack_start(self.profile, False, False, 0)
            apply_profile = Gtk.Button(label="Apply profile")
            apply_profile.connect("clicked", self.apply_profile)
            profile_row.pack_start(apply_profile, False, False, 0)
            self.pack_start(profile_row, False, False, 0)

            separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
            self.pack_start(separator, False, False, 4)
            idle_title = Gtk.Label()
            idle_title.set_markup("<b>Idle management</b>")
            idle_title.set_xalign(0)
            self.pack_start(idle_title, False, False, 0)
            self.idle_status = Gtk.Label(label="hypridle status not loaded")
            self.idle_status.set_xalign(0)
            self.pack_start(self.idle_status, False, False, 0)
            self.idle_switch = Gtk.Switch()
            self.idle_switch.connect("notify::active", self.idle_changed)
            active_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            active_row.pack_start(Gtk.Label(label="Run hypridle now"), False, False, 0)
            active_row.pack_end(self.idle_switch, False, False, 0)
            self.pack_start(active_row, False, False, 0)
            self.idle_enabled = Gtk.CheckButton(label="Start hypridle automatically with my user session")
            self.idle_enabled.connect("toggled", self.idle_autostart_changed)
            self.pack_start(self.idle_enabled, False, False, 0)

            separator = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
            self.pack_start(separator, False, False, 4)
            session_title = Gtk.Label()
            session_title.set_markup("<b>Session</b>")
            session_title.set_xalign(0)
            self.pack_start(session_title, False, False, 0)
            actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            lock = Gtk.Button(label="Lock screen")
            lock.connect("clicked", self.lock)
            suspend = Gtk.Button(label="Suspend")
            suspend.connect("clicked", self.suspend)
            actions.pack_start(lock, False, False, 0)
            actions.pack_start(suspend, False, False, 0)
            self.pack_start(actions, False, False, 0)

            footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.status = Gtk.Label(label="Power controls use powerprofilesctl, systemd user services and logind when available.")
            self.status.set_xalign(0)
            self.status.set_line_wrap(True)
            footer.pack_start(self.status, True, True, 0)
            refresh = Gtk.Button(label="Refresh")
            refresh.connect("clicked", lambda *_: self.refresh())
            footer.pack_end(refresh, False, False, 0)
            self.pack_start(footer, False, False, 0)

        def refresh(self):
            self._updating = True
            batteries = battery_status()
            if batteries:
                lines = []
                for item in batteries:
                    details = [item.get("name", "Power device")]
                    for key in ("status", "capacity", "online", "model_name"):
                        if item.get(key):
                            suffix = "%" if key == "capacity" else ""
                            details.append(f"{key.replace('_', ' ')}: {item[key]}{suffix}")
                    lines.append(" · ".join(details))
                self.battery_label.set_text("\n".join(lines))
            else:
                self.battery_label.set_text("No battery or external power supply was reported by /sys/class/power_supply.")
            try:
                current = power_profile_status()
                self.profile.set_active_id(current)
            except ModuleError as error:
                self.status.set_text(str(error))
            try:
                idle = idle_service_status()
                self.idle_switch.set_active(idle["active"])
                self.idle_enabled.set_active(idle["enabled"])
                self.idle_status.set_text(
                    f"hypridle.service · {'running' if idle['active'] else 'stopped'} · "
                    f"{'enabled at login' if idle['enabled'] else 'not enabled at login'}"
                )
            except ModuleError as error:
                self.idle_status.set_text(str(error))
            self._updating = False
            return False

        def report(self, heading, error):
            self.status.set_text(f"{heading}: {error}")

        def apply_profile(self, _button):
            try:
                profile = self.profile.get_active_id()
                if not profile:
                    raise ModuleError("Select a power profile first.")
                set_power_profile(profile)
                self.refresh()
            except ModuleError as error:
                self.report("Could not apply power profile", error)

        def idle_changed(self, widget, _property):
            if self._updating:
                return
            try:
                set_idle_service("start" if widget.get_active() else "stop")
                self.refresh()
            except ModuleError as error:
                self.report("Could not change hypridle state", error)
                self.refresh()

        def idle_autostart_changed(self, widget):
            if self._updating:
                return
            try:
                set_idle_service("enable" if widget.get_active() else "disable")
                self.refresh()
            except ModuleError as error:
                self.report("Could not change hypridle autostart", error)
                self.refresh()

        def lock(self, _button):
            try:
                lock_session()
            except ModuleError as error:
                self.report("Could not lock session", error)

        def suspend(self, _button):
            try:
                suspend_session()
            except ModuleError as error:
                self.report("Could not suspend system", error)

    return PowerPage()


def create_theme_studio_page(Gtk, Gdk, GLib):
    from theme_studio import (
        ThemeStudioError, active_theme, apply_theme, create_theme,
        duplicate_theme, list_theme_files, list_themes, load_theme_palette,
        read_theme_file, save_theme_file, save_theme_palette,
    )
    import json
    import re

    class ThemeStudioPage(Gtk.Box):
        roles = (
            ("primary", "Accent"), ("on_primary", "Accent text"),
            ("surface", "Window background"), ("on_surface", "Main text"),
            ("surface_container", "Control / card surface"),
            ("on_surface_variant", "Secondary text"),
            ("secondary", "Secondary accent"), ("on_secondary", "Secondary text"),
            ("tertiary", "Tertiary accent"), ("on_tertiary", "Tertiary text"),
            ("error", "Error"), ("on_error", "Error text"),
            ("outline_variant", "Borders"), ("hover", "Hover surface"),
            ("on_hover", "Hover text"),
        )

        def __init__(self):
            super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.set_border_width(12)
            active = active_theme()
            self.themes = list_themes()
            self.theme_ids = [item["id"] for item in self.themes]
            self.theme_id = active["theme"] if active["theme"] in self.theme_ids else (
                "macos" if "macos" in self.theme_ids else (self.theme_ids[0] if self.theme_ids else "")
            )
            self.mode = active.get("mode", "dark")
            self.palette = {}
            self.current_file = ""
            self._loading_editor = False
            self._dirty_pages = set()
            self._build()
            self.refresh()

        def _button(self, label, callback, style=None):
            button = Gtk.Button(label=label)
            if style:
                button.get_style_context().add_class(style)
            button.connect("clicked", callback)
            return button

        def _build(self):
            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
            self.theme_combo = Gtk.ComboBoxText()
            self.theme_combo.set_hexpand(True)
            self.theme_combo.connect("changed", self._theme_changed)
            top.pack_start(self.theme_combo, True, True, 0)
            top.pack_start(self._button("＋ New", self.create_new_theme), False, False, 0)
            top.pack_start(self._button("Duplicate", self.duplicate_selected), False, False, 0)
            self.mode_combo = Gtk.ComboBoxText()
            self.mode_combo.append("dark", "Dark")
            self.mode_combo.append("light", "Light")
            self.mode_combo.set_active_id(self.mode)
            self.mode_combo.connect("changed", self._mode_changed)
            top.pack_start(self.mode_combo, False, False, 0)
            self.pack_start(top, False, False, 0)

            # Primary actions stay pinned above the editor and are visible on
            # every tab, including on displays with limited vertical space.
            action_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            action_hint = Gtk.Label(label="Edit any section, then Apply to save and activate the selected theme.")
            action_hint.set_xalign(0)
            action_hint.set_line_wrap(True)
            action_hint.set_hexpand(True)
            action_hint.get_style_context().add_class("hd-muted")
            action_bar.pack_start(action_hint, True, True, 0)
            action_bar.pack_end(self._button("Cancel", self.cancel_changes), False, False, 0)
            action_bar.pack_end(self._button("Apply", self.apply_selected, "suggested-action"), False, False, 0)
            action_bar.get_style_context().add_class("hd-card")
            action_bar.set_border_width(8)
            self.pack_start(action_bar, False, False, 0)

            intro = Gtk.Label(label="Create, duplicate and visually edit complete theme packages. Built-in themes are never modified; saving creates a user copy.")
            intro.set_xalign(0)
            intro.set_line_wrap(True)
            intro.get_style_context().add_class("hd-muted")
            self.pack_start(intro, False, False, 0)

            tabs = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            for label, page in (("Visual", "visual"), ("All parameters", "properties"), ("Palette JSON", "palette"), ("Theme files", "files")):
                tabs.pack_start(self._button(label, lambda _b, p=page: self.editor_stack.set_visible_child_name(p)), False, False, 0)
            self.pack_start(tabs, False, False, 0)

            self.editor_stack = Gtk.Stack()
            self.editor_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
            self.editor_stack.set_vexpand(True)

            visual_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            visual_note = Gtk.Label(label="Color roles for the selected appearance mode. Every other TOML parameter has a typed control in All parameters.")
            visual_note.set_xalign(0)
            visual_note.get_style_context().add_class("hd-muted")
            visual_page.pack_start(visual_note, False, False, 0)
            visual_body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
            self.swatches = Gtk.Grid()
            self.swatches.set_column_spacing(14)
            self.swatches.set_row_spacing(9)
            self.color_buttons = {}
            for index, (role, label) in enumerate(self.roles):
                row, col = divmod(index, 2)
                name = Gtk.Label(label=label)
                name.set_xalign(0)
                picker = Gtk.ColorButton()
                picker.set_use_alpha(False)
                picker.set_title(label)
                self.color_buttons[role] = picker
                picker.connect("color-set", self._visual_color_changed)
                self.swatches.attach(name, col * 2, row, 1, 1)
                self.swatches.attach(picker, col * 2 + 1, row, 1, 1)
            visual_scroll = Gtk.ScrolledWindow()
            visual_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            visual_scroll.add(self.swatches)
            visual_scroll.set_hexpand(True)
            visual_body.pack_start(visual_scroll, True, True, 0)
            preview = Gtk.Frame(label="Live appearance preview")
            preview.set_size_request(260, -1)
            preview_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            preview_box.set_border_width(12)
            preview_box.set_name("hyprdesk-theme-preview")
            preview_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            preview_dot = Gtk.Label(label="●  ●  ●")
            preview_dot.set_name("hd-theme-preview-dots")
            preview_header.pack_start(preview_dot, False, False, 0)
            preview_title = Gtk.Label(label="System Settings")
            preview_title.set_xalign(0)
            preview_title.set_hexpand(True)
            preview_title.get_style_context().add_class("hd-section")
            preview_header.pack_start(preview_title, True, True, 0)
            preview_box.pack_start(preview_header, False, False, 0)
            preview_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            preview_card.set_border_width(10)
            preview_card.set_name("hd-theme-preview-card")
            preview_card.pack_start(Gtk.Label(label="Appearance"), False, False, 0)
            preview_desc = Gtk.Label(label="Your desktop, styled consistently.")
            preview_desc.set_line_wrap(True)
            preview_desc.set_xalign(0)
            preview_card.pack_start(preview_desc, False, False, 0)
            preview_action = Gtk.Button(label="Accent action")
            preview_action.set_name("hd-theme-preview-action")
            preview_card.pack_start(preview_action, False, False, 0)
            preview_entry = Gtk.Entry()
            preview_entry.set_text("Preview input")
            preview_card.pack_start(preview_entry, False, False, 0)
            preview_box.pack_start(preview_card, True, True, 0)
            preview_status = Gtk.Label(label="●  Active appearance")
            preview_status.set_xalign(0)
            preview_status.set_name("hd-theme-preview-status")
            preview_box.pack_start(preview_status, False, False, 0)
            preview.add(preview_box)
            visual_body.pack_start(preview, True, True, 0)
            self.preview_provider = Gtk.CssProvider()
            for widget in (preview_box, preview_card, preview_action, preview_status, preview_dot):
                widget.get_style_context().add_provider(self.preview_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            visual_page.pack_start(visual_body, True, True, 0)
            self.editor_stack.add_named(visual_page, "visual")

            properties_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
            properties_note = Gtk.Label(label="Complete visual control: choose each theme TOML file to edit every setting, including fonts, font sizes, icon/cursor themes, cursor size, Qt platform theme, Hyprland borders and rounding, plus all Noctalia bar, dock and widget parameters. Booleans, numbers, colors, lists and text use matching controls.")
            properties_note.set_xalign(0)
            properties_note.set_line_wrap(True)
            properties_note.get_style_context().add_class("hd-muted")
            properties_page.pack_start(properties_note, False, False, 0)
            self.property_file_combo = Gtk.ComboBoxText()
            self.property_file_combo.connect("changed", self._property_file_changed)
            properties_page.pack_start(self.property_file_combo, False, False, 0)
            element_tools = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            element_label = Gtk.Label(label="Element")
            element_label.get_style_context().add_class("hd-muted")
            element_tools.pack_start(element_label, False, False, 0)
            self.property_element_combo = Gtk.ComboBoxText()
            self.property_element_combo.append("__all__", "All elements")
            self.property_element_combo.set_active_id("__all__")
            self.property_element_combo.connect("changed", self._filter_properties)
            self.property_element_combo.set_hexpand(True)
            element_tools.pack_start(self.property_element_combo, True, True, 0)
            properties_page.pack_start(element_tools, False, False, 0)
            property_tools = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.property_search = Gtk.SearchEntry()
            self.property_search.set_placeholder_text("Search setting, value or element…")
            self.property_search.set_hexpand(True)
            self.property_search.connect("search-changed", self._filter_properties)
            property_tools.pack_start(self.property_search, True, True, 0)
            self.property_count = Gtk.Label(label="0 settings")
            self.property_count.get_style_context().add_class("hd-muted")
            property_tools.pack_end(self.property_count, False, False, 0)
            properties_page.pack_start(property_tools, False, False, 0)
            self.property_grid = Gtk.Grid()
            self.property_grid.set_column_spacing(14)
            self.property_grid.set_row_spacing(8)
            self.property_rows = {}
            self.property_scroll = Gtk.ScrolledWindow()
            self.property_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
            self.property_scroll.add(self.property_grid)
            property_body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            property_body.pack_start(self.property_scroll, True, True, 0)
            self.element_preview = Gtk.Frame(label="Selected element preview")
            self.element_preview.set_size_request(280, -1)
            self.element_preview.set_vexpand(True)
            preview_content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            preview_content.set_border_width(12)
            self.element_preview_title = Gtk.Label(label="Desktop element")
            self.element_preview_title.set_xalign(0)
            self.element_preview_title.get_style_context().add_class("hd-section")
            preview_content.pack_start(self.element_preview_title, False, False, 0)
            self.element_preview_surface = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.element_preview_surface.set_border_width(12)
            self.element_preview_surface.set_name("hd-element-preview-surface")
            self.element_preview_caption = Gtk.Label(label="Live sample")
            self.element_preview_caption.set_xalign(0)
            self.element_preview_caption.set_line_wrap(True)
            self.element_preview_surface.pack_start(self.element_preview_caption, False, False, 0)
            self.element_preview_button = Gtk.Button(label="Primary action")
            self.element_preview_surface.pack_start(self.element_preview_button, False, False, 0)
            self.element_preview_entry = Gtk.Entry()
            self.element_preview_entry.set_text("Sample input")
            self.element_preview_surface.pack_start(self.element_preview_entry, False, False, 0)
            preview_content.pack_start(self.element_preview_surface, False, False, 0)
            preview_help = Gtk.Label(label="Preview updates as you edit controls. Actual rendering depends on Noctalia, GTK, Qt and the compositor supporting each setting.")
            preview_help.set_xalign(0)
            preview_help.set_line_wrap(True)
            preview_help.get_style_context().add_class("hd-muted")
            preview_content.pack_start(preview_help, False, False, 0)
            self.element_preview.add(preview_content)
            property_body.pack_start(self.element_preview, False, False, 0)
            properties_page.pack_start(property_body, True, True, 0)
            self.element_preview_provider = Gtk.CssProvider()
            for widget in (self.element_preview_surface, self.element_preview_button, self.element_preview_entry):
                widget.get_style_context().add_provider(
                    self.element_preview_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
                )
            self.property_widgets = {}
            self.property_files = []
            self._property_loading = False
            self.editor_stack.add_named(properties_page, "properties")

            palette_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
            hint = Gtk.Label(label="Edit the selected light/dark palette object. Save validates the JSON and preserves the other appearance mode.")
            hint.set_xalign(0)
            hint.set_line_wrap(True)
            hint.get_style_context().add_class("hd-muted")
            palette_page.pack_start(hint, False, False, 0)
            self.palette_view, self.palette_buffer = self._make_editor()
            self.palette_buffer.connect("changed", self._editor_changed, "palette")
            palette_scroll = Gtk.ScrolledWindow()
            palette_scroll.add(self.palette_view)
            palette_page.pack_start(palette_scroll, True, True, 0)
            self.editor_stack.add_named(palette_page, "palette")

            files_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
            file_toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
            self.file_combo = Gtk.ComboBoxText()
            self.file_combo.set_hexpand(True)
            self.file_combo.connect("changed", self._file_changed)
            file_toolbar.pack_start(self.file_combo, True, True, 0)
            file_toolbar.pack_start(self._button("GitHub Dark", lambda *_: self.set_editor_theme("dark")), False, False, 0)
            file_toolbar.pack_start(self._button("GitHub Light", lambda *_: self.set_editor_theme("light")), False, False, 0)
            files_page.pack_start(file_toolbar, False, False, 0)
            file_hint = Gtk.Label(label="Simple code editor · JSON / TOML / CSS · automatic syntax colors · 1 MiB file limit")
            file_hint.set_xalign(0)
            file_hint.get_style_context().add_class("hd-muted")
            files_page.pack_start(file_hint, False, False, 0)
            self.file_view, self.file_buffer = self._make_editor()
            self.file_buffer.connect("changed", self._editor_changed, "files")
            file_scroll = Gtk.ScrolledWindow()
            file_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
            file_scroll.add(self.file_view)
            files_page.pack_start(file_scroll, True, True, 0)
            self.editor_stack.add_named(files_page, "files")
            self.pack_start(self.editor_stack, True, True, 0)

            bottom = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
            self.status = Gtk.Label(label="Ready")
            self.status.set_xalign(0)
            self.status.set_line_wrap(True)
            bottom.pack_start(self.status, True, True, 0)
            bottom.pack_start(self._button("Reload", lambda *_: self.load_selected()), False, False, 0)
            self.pack_start(bottom, False, False, 0)
            self.set_editor_theme("dark")

        def _visual_color_changed(self, *_args):
            self._mark_dirty("visual")
            self._update_palette_preview()

        def _update_palette_preview(self):
            if not hasattr(self, "preview_provider"):
                return
            colors = {}
            for role, picker in self.color_buttons.items():
                rgba = picker.get_rgba()
                colors[role] = "#{:02X}{:02X}{:02X}".format(
                    round(rgba.red * 255), round(rgba.green * 255), round(rgba.blue * 255)
                )
            for role, fallback in (
                ("surface", "#323232"), ("on_surface", "#FFFFFF"),
                ("surface_container", "#424242"), ("primary", "#0A84FF"),
                ("on_primary", "#FFFFFF"), ("outline_variant", "#666666"),
            ):
                colors.setdefault(role, fallback)
            css = (
                "#hyprdesk-theme-preview { background-color: %(surface)s; color: %(on_surface)s; }"
                "#hd-theme-preview-card { background-color: %(surface_container)s; color: %(on_surface)s; "
                "border: 1px solid %(outline_variant)s; border-radius: 12px; padding: 8px; }"
                "#hd-theme-preview-action { background-color: %(primary)s; color: %(on_primary)s; border-radius: 8px; }"
                "#hd-theme-preview-status, #hd-theme-preview-dots { color: %(primary)s; }"
            ) % colors
            try:
                self.preview_provider.load_from_data(css.encode("utf-8"))
            except Exception:
                pass

        def _property_element(self, path):
            parts = path.split(".")
            # Widgets are independently configurable components: do not group
            # every widget under one generic "widget" bucket.
            if parts[0] == "widget" and len(parts) > 1:
                depth = 3 if len(parts) > 2 and parts[2] == "actions" else 2
                return ".".join(parts[:depth])
            if parts[0] == "shell" and len(parts) > 1:
                return ".".join(parts[:2])
            if parts[0] == "bar" and len(parts) > 1:
                return ".".join(parts[:2])
            if parts[0] == "hot_corners" and len(parts) > 1:
                return ".".join(parts[:2])
            return parts[0]

        def _property_element_label(self, element):
            labels = {
                "bar.default": "Menu bar", "dock": "Dock",
                "shell.panel": "Panels & popovers", "shell.launcher": "Spotlight / launcher",
                "shell.window_switcher": "App switcher", "shell.animation": "Animations",
                "shell.shadow": "Shadows", "shell.screen_corners": "Screen corners",
                "widget.apple": "Apple menu button", "widget.apple.actions": "Apple menu actions",
                "widget.spotlight": "Spotlight button", "widget.active_window": "Active window title",
                "widget.control-center": "Control Center button", "widget.clock": "Clock widget",
                "widget.network": "Network widget", "widget.bluetooth": "Bluetooth widget",
                "hot_corners": "Hot corners", "notification": "Notifications",
                "osd": "Volume / brightness HUD", "shell.session": "Power / session dialog",
                "lockscreen": "Lock screen", "theme": "Theme metadata",
                "bar": "Menu bar", "shell": "Shell",
            }
            return labels.get(element, element.replace(".", " › ").replace("_", " ").title())

        def _filter_properties(self, *_args):
            query = self.property_search.get_text().casefold().strip()
            selected_element = self.property_element_combo.get_active_id() or "__all__"
            visible = 0
            values = {}
            if query:
                try:
                    values = self._property_values()
                except Exception:
                    values = {}
            for path, (label, widget) in self.property_rows.items():
                element = self._property_element(path)
                element_match = selected_element == "__all__" or element == selected_element
                query_match = not query or query in path.casefold() or query in str(values.get(path, "")).casefold()
                match = element_match and query_match
                label.set_visible(match)
                widget.set_visible(match)
                visible += int(match)
            if hasattr(self, "property_count"):
                total = sum(
                    1 for path in self.property_rows
                    if selected_element == "__all__" or self._property_element(path) == selected_element
                )
                self.property_count.set_text(
                    f"{visible} / {total} settings" if query else f"{visible} settings"
                )
            self._update_element_preview(selected_element)

        def _update_element_preview(self, selected_element="__all__"):
            if not hasattr(self, "element_preview_provider"):
                return
            element = selected_element if selected_element != "__all__" else "dock"
            title = self._property_element_label(element) if element != "dock" else "All elements · sample"
            samples = {
                "bar.default": ("Menu bar", "Finder     File     Edit     View     Window", "Menu bar sample"),
                "dock": ("Dock", "Finder   Browser   Files   Terminal", "Dock sample"),
                "shell.panel": ("Panels & popovers", "Control Center · Wi-Fi · Bluetooth · Sound", "Floating glass panel"),
                "shell.launcher": ("Spotlight / launcher", "Search apps, files and actions…", "Launcher sample"),
                "shell.window_switcher": ("App switcher", "Finder     Browser     Terminal", "Window switcher sample"),
                "notification": ("Notifications", "Messages · New notification received", "Notification banner"),
                "osd": ("Volume / brightness HUD", "Volume                         75%", "On-screen display"),
                "lockscreen": ("Lock screen", "Monday, 9:41 AM", "Lock screen sample"),
                "shell.session": ("Power / session dialog", "Sleep     Restart     Shut Down", "Session dialog"),
                "hot_corners": ("Hot corners", "Top-left · Top-right · Bottom-left · Bottom-right", "Hot corner actions"),
            }
            for key, label in (("widget.apple", "Apple menu"), ("widget.spotlight", "Spotlight button"),
                               ("widget.active_window", "Active window title"), ("widget.control-center", "Control Center button"),
                               ("widget.clock", "Clock widget"), ("widget.network", "Network widget"),
                               ("widget.bluetooth", "Bluetooth widget")):
                samples[key] = (label, label + "   •   Active", "Menu bar widget")
            caption, sample, kind = samples.get(element, (title, "Preview of " + title.lower(), "Theme component"))
            self.element_preview_title.set_text(title)
            self.element_preview_caption.set_text(sample)
            self.element_preview_button.set_label(kind)
            palette = self.palette if isinstance(self.palette, dict) else {}
            surface = palette.get("surface", "#323232")
            foreground = palette.get("on_surface", "#FFFFFF")
            control = palette.get("surface_container", "#424242")
            accent = palette.get("primary", "#0A84FF")
            accent_text = palette.get("on_primary", "#FFFFFF")
            outline = palette.get("outline_variant", "#666666")
            values = {}
            try:
                values = self._property_values()
            except Exception:
                pass
            def setting(*names, default=None):
                for name in names:
                    value = values.get(name)
                    if value is not None:
                        return value
                return default
            rounding = setting(element + ".radius", element + ".rounding", "dock.radius", default=12)
            try:
                rounding = max(0, min(100, float(rounding)))
            except (TypeError, ValueError):
                rounding = 12
            border_width = setting(element + ".border_width", "dock.border_width", default=1)
            try:
                border_width = max(0, min(12, float(border_width)))
            except (TypeError, ValueError):
                border_width = 1
            opacity = setting(element + ".background_opacity", "dock.background_opacity", "bar.default.background_opacity", default=0.92)
            try:
                opacity = max(0.05, min(1.0, float(opacity)))
            except (TypeError, ValueError):
                opacity = 0.92
            font_size = setting(element + ".font_size", "bar.default.font_size", default=10)
            try:
                font_size = max(6, min(32, float(font_size)))
            except (TypeError, ValueError):
                font_size = 10
            css = (
                "#hd-element-preview-surface { background-color: %(control)s; color: %(foreground)s; "
                "border: %(border_width)spx solid %(outline)s; border-radius: %(rounding)spx; "
                "padding: 10px; opacity: %(opacity)s; font-size: %(font_size)spx; }"
                "#hd-element-preview-surface label { color: %(foreground)s; }"
                "#hd-element-preview-surface button { background-color: %(accent)s; color: %(accent_text)s; "
                "border: %(border_width)spx solid %(outline)s; border-radius: %(rounding)spx; "
                "padding: 6px 10px; }"
                "#hd-element-preview-surface entry { background-color: %(surface)s; color: %(foreground)s; "
                "border: %(border_width)spx solid %(outline)s; border-radius: %(rounding)spx; }"
            ) % {
                "control": control, "foreground": foreground, "border_width": border_width,
                "outline": outline, "rounding": rounding, "opacity": opacity,
                "font_size": font_size, "accent": accent, "accent_text": accent_text,
                "surface": surface,
            }
            try:
                self.element_preview_provider.load_from_data(css.encode("utf-8"))
            except Exception:
                pass

        def _mark_dirty(self, page):
            self._dirty_pages.add(page)
            if hasattr(self, "status"):
                names = {"visual": "Visual colors", "palette": "Palette JSON", "properties": "Theme parameters", "files": "Theme files"}
                pending = ", ".join(names.get(item, item) for item in sorted(self._dirty_pages))
                self.status.set_text(f"Unsaved changes: {pending} · Apply to save and activate, or Cancel to discard.")

        def _editor_changed(self, _buffer, page):
            if not self._loading_editor:
                self._mark_dirty(page)

        def _make_editor(self):
            view = Gtk.TextView()
            view.set_monospace(True)
            view.set_wrap_mode(Gtk.WrapMode.NONE)
            view.set_left_margin(12)
            view.set_right_margin(12)
            view.set_top_margin(10)
            view.set_bottom_margin(10)
            buffer = view.get_buffer()
            for name, color in (
                ("keyword", "#ff7b72"), ("string", "#a5d6ff"),
                ("number", "#79c0ff"), ("comment", "#8b949e"),
                ("key", "#d2a8ff"), ("selector", "#7ee787"),
            ):
                buffer.create_tag(name, foreground=color)
            buffer.connect("changed", self._highlight_buffer, buffer)
            return view, buffer

        def set_editor_theme(self, mode):
            if mode == "dark":
                css = "textview { background: #0d1117; color: #e6edf3; caret-color: #e6edf3; } textview text selection { background-color: #264f78; color: #ffffff; }"
            else:
                css = "textview { background: #ffffff; color: #1f2328; caret-color: #1f2328; } textview text selection { background-color: #b6e3ff; color: #1f2328; }"
            provider = Gtk.CssProvider()
            provider.load_from_data(css.encode("utf-8"))
            for view in (self.palette_view, self.file_view):
                view.get_style_context().add_provider(provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            self.editor_theme = mode
            colors = (
                {"keyword": "#ff7b72", "string": "#a5d6ff", "number": "#79c0ff", "comment": "#8b949e", "key": "#d2a8ff", "selector": "#7ee787"}
                if mode == "dark" else
                {"keyword": "#cf222e", "string": "#0a3069", "number": "#0550ae", "comment": "#6e7781", "key": "#8250df", "selector": "#116329"}
            )
            for view in (self.palette_view, self.file_view):
                table = view.get_buffer().get_tag_table()
                for name, color in colors.items():
                    tag = table.lookup(name)
                    if tag:
                        tag.set_property("foreground", color)

        def _highlight_buffer(self, buffer, _changed, _data=None):
            if self._loading_editor:
                return
            start, end = buffer.get_bounds()
            source = buffer.get_text(start, end, True)
            for tag in ("keyword", "string", "number", "comment", "key", "selector"):
                buffer.remove_tag_by_name(tag, start, end)
            patterns = (
                ("comment", r"(?m)^\s*#.*$|/\*.*?\*/"),
                ("string", r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\''),
                ("key", r'(?m)^\s*["\']?[A-Za-z_][\w.-]*["\']?\s*(?=:|=)'),
                ("selector", r"(?m)^[.#][A-Za-z_][\w-]*"),
                ("number", r"(?<![\w])(?:#[0-9A-Fa-f]{3,8}|\b\d+(?:\.\d+)?\b)"),
                ("keyword", r"\b(?:true|false|null|None|enabled|disabled)\b"),
            )
            for tag, pattern in patterns:
                for match in re.finditer(pattern, source):
                    a = buffer.get_iter_at_offset(match.start())
                    b = buffer.get_iter_at_offset(match.end())
                    buffer.apply_tag_by_name(tag, a, b)

        def _set_buffer(self, buffer, content):
            self._loading_editor = True
            buffer.set_text(content)
            self._loading_editor = False
            self._highlight_buffer(buffer, None)

        def _prompt(self, title, placeholder):
            dialog = Gtk.Dialog(title=title, transient_for=self.get_toplevel(), modal=True)
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.add_button("Create", Gtk.ResponseType.OK)
            entry = Gtk.Entry()
            entry.set_placeholder_text(placeholder)
            entry.set_activates_default(True)
            dialog.set_default_response(Gtk.ResponseType.OK)
            area = dialog.get_content_area()
            area.set_spacing(8)
            area.set_border_width(12)
            area.pack_start(entry, False, False, 0)
            dialog.show_all()
            response = dialog.run()
            value = entry.get_text().strip()
            dialog.destroy()
            return value if response == Gtk.ResponseType.OK else ""

        def create_new_theme(self, _button):
            name = self._prompt("Create theme", "Theme name")
            if not name:
                return
            try:
                new_id = create_theme(name)
                self.theme_id = new_id
                self.refresh()
                self.status.set_text(f"Created editable theme: {new_id}")
            except (ThemeStudioError, OSError) as error:
                self.status.set_text(f"Could not create theme: {error}")

        def duplicate_selected(self, _button):
            if not self.theme_id:
                return
            name = self._prompt("Duplicate theme", "Name for the copy")
            if not name:
                return
            try:
                new_id = duplicate_theme(self.theme_id, name)
                self.theme_id = new_id
                self.refresh()
                self.status.set_text(f"Duplicated theme as {new_id}")
            except (ThemeStudioError, OSError) as error:
                self.status.set_text(f"Could not duplicate theme: {error}")

        def _theme_changed(self, combo):
            selected = combo.get_active_id()
            if selected and selected != self.theme_id:
                if self._dirty_pages:
                    combo.set_active_id(self.theme_id)
                    self.status.set_text("Apply or Cancel the current edits before switching themes.")
                    return
                self.theme_id = selected
                self.load_selected()

        def _mode_changed(self, combo):
            selected = combo.get_active_id()
            if selected and selected != self.mode:
                if self._dirty_pages:
                    combo.set_active_id(self.mode)
                    self.status.set_text("Apply or Cancel the current edits before switching appearance modes.")
                    return
                self.mode = selected
                self.load_selected()

        def refresh(self):
            self.themes = list_themes()
            self.theme_ids = [item["id"] for item in self.themes]
            self.theme_combo.remove_all()
            for item in self.themes:
                self.theme_combo.append(item["id"], f'{item["name"]} · {item["source"]}')
            if self.theme_id not in self.theme_ids:
                active = active_theme()
                self.theme_id = active["theme"] if active["theme"] in self.theme_ids else (
                    "macos" if "macos" in self.theme_ids else (self.theme_ids[0] if self.theme_ids else "")
                )
            if self.theme_id:
                self.theme_combo.set_active_id(self.theme_id)
            self.load_selected()

        def load_selected(self):
            self._dirty_pages.clear()
            if not self.theme_id:
                self.status.set_text("No theme packages were found.")
                return
            try:
                self.palette = load_theme_palette(self.theme_id, self.mode)
                for role, picker in self.color_buttons.items():
                    rgba = Gdk.RGBA()
                    rgba.parse(self.palette[role])
                    picker.set_rgba(rgba)
                self._update_palette_preview()
                self._set_buffer(self.palette_buffer, json.dumps(self.palette, indent=2, ensure_ascii=False) + "\n")
                self.refresh_files()
                self.refresh_properties()
                self.status.set_text(f"Loaded {self.theme_id} · {self.mode}")
            except (ThemeStudioError, KeyError, OSError) as error:
                self.status.set_text(str(error))

        def refresh_files(self):
            try:
                files = list_theme_files(self.theme_id)
                previous = self.current_file
                self.file_combo.remove_all()
                self.current_file = ""
                for item in files:
                    self.file_combo.append(item, item)
                selected = previous if previous in files else (files[0] if files else "")
                if selected:
                    self.file_combo.set_active_id(selected)
                else:
                    self._set_buffer(self.file_buffer, "")
            except (ThemeStudioError, OSError) as error:
                self.status.set_text(str(error))

        def _flatten_toml(self, value, prefix=""):
            rows = []
            for key, item in value.items():
                path = f"{prefix}.{key}" if prefix else str(key)
                if isinstance(item, dict):
                    rows.extend(self._flatten_toml(item, path))
                else:
                    rows.append((path, item))
            return rows

        def refresh_properties(self):
            try:
                self._property_loading = True
                # Every structured theme document is exposed here, not just the
                # small system.toml file. This includes nested light/dark and
                # terminal palettes stored in JSON.
                files = [
                    name for name in list_theme_files(self.theme_id)
                    if name.lower().endswith((".toml", ".json"))
                ]
                self.property_files = files
                self.property_file_combo.remove_all()
                for name in files:
                    self.property_file_combo.append(name, name)
                if files:
                    selected = self.current_property_file if getattr(self, "current_property_file", "") in files else files[0]
                    self.property_file_combo.set_active_id(selected)
                    self._load_property_controls(selected)
                else:
                    self._clear_property_controls()
                self._property_loading = False
            except (ThemeStudioError, OSError, ValueError) as error:
                self._property_loading = False
                self.status.set_text(f"Could not load visual properties: {error}")

        def _clear_property_controls(self):
            for child in self.property_grid.get_children():
                self.property_grid.remove(child)
            self.property_widgets = {}
            self.property_list_values = {}
            self.property_rows = {}

        def _property_file_changed(self, combo):
            selected = combo.get_active_id()
            if not selected or self._property_loading:
                return
            if "properties" in self._dirty_pages and selected != self.current_property_file:
                self._property_loading = True
                combo.set_active_id(self.current_property_file)
                self._property_loading = False
                self.status.set_text("Apply or Cancel the edited parameters before opening another file.")
                return
            self._load_property_controls(selected)

        def _flatten_toml(self, value, prefix=""):
            rows = []
            for key, item in value.items():
                path = f"{prefix}.{key}" if prefix else str(key)
                if isinstance(item, dict):
                    rows.extend(self._flatten_toml(item, path))
                else:
                    rows.append((path, item))
            return rows

        def _property_choices(self, path, value):
            key = path.rsplit(".", 1)[-1].casefold()
            choices = {
                "mode": ("auto", "dark", "light"),
                "shell_mode": ("follow", "dark", "light"),
                "source": ("custom", "wallpaper", "system"),
                "position": ("top", "bottom", "left", "right", "center"),
                "position_x": ("left", "center", "right"),
                "position_y": ("top", "center", "bottom"),
                "placement": ("floating", "docked"),
                "control_center_placement": ("floating", "docked"),
                "launcher_placement": ("floating", "docked"),
                "clipboard_placement": ("floating", "docked"),
                "session_placement": ("floating", "docked"),
                "wallpaper_placement": ("floating", "docked"),
                "layer": ("background", "bottom", "top", "overlay"),
                "layout": ("simple", "compact", "grid", "vertical", "horizontal"),
                "style": ("icons", "list", "grid", "compact"),
                "orientation": ("horizontal", "vertical"),
                "transparency_mode": ("none", "blur", "glass", "transparent"),
                "floating_layer": ("background", "bottom", "top", "overlay"),
                "launcher_position": ("top_left", "top_center", "top_right", "center", "bottom_center"),
                "control_center_position": ("top_left", "top_center", "top_right", "center", "bottom_center"),
                "clipboard_position": ("top_left", "top_center", "top_right", "center", "bottom_center"),
                "session_position": ("top_left", "top_center", "top_right", "center", "bottom_center"),
                "wallpaper_position": ("top_left", "top_center", "top_right", "center", "bottom_center"),
                "font_weight": ("300", "400", "500", "600", "700", "800", "900"),
                "title_scroll": ("none", "always", "hover"),
            }
            options = choices.get(key)
            if options and str(value) in options:
                return options
            return None

        def _load_property_controls(self, relative_path):
            import tomllib
            self.current_property_file = relative_path
            source = read_theme_file(self.theme_id, relative_path)
            suffix = relative_path.lower().rsplit(".", 1)[-1]
            parsed = tomllib.loads(source) if suffix == "toml" else json.loads(source)
            if not isinstance(parsed, dict):
                raise ThemeStudioError("Theme documents must contain a top-level object/table.")
            self._clear_property_controls()
            self._property_source = source
            self._property_document = parsed
            if hasattr(self, "property_search"):
                self.property_search.set_text("")
            rows = self._flatten_toml(parsed)
            elements = sorted({self._property_element(path) for path, _value in rows})
            self.property_element_combo.remove_all()
            self.property_element_combo.append("__all__", "All elements")
            for element in elements:
                self.property_element_combo.append(
                    element, self._property_element_label(element)
                )
            self.property_element_combo.set_active_id("__all__")
            display_row = 0
            previous_section = None
            for path, value in rows:
                section = path.split(".", 1)[0]
                if section != previous_section:
                    section_label = Gtk.Label(label=section.replace("_", " ").upper())
                    section_label.set_xalign(0)
                    section_label.get_style_context().add_class("hd-section")
                    self.property_grid.attach(section_label, 0, display_row, 2, 1)
                    display_row += 1
                    previous_section = section
                label = Gtk.Label(label=path.replace(".", "  ›  "))
                label.set_xalign(0)
                label.set_selectable(True)
                label.set_tooltip_text(path)
                self.property_grid.attach(label, 0, display_row, 1, 1)
                if isinstance(value, bool):
                    widget = Gtk.Switch()
                    widget.set_active(value)
                    kind = "bool"
                elif isinstance(value, (int, float)) and not isinstance(value, bool):
                    key = path.rsplit(".", 1)[-1].casefold()
                    if key in ("opacity", "background_opacity", "alpha", "tint_intensity"):
                        low, high, step = 0.0, 1.0, 0.01
                    elif "font_size" in key:
                        low, high, step = 6.0, 96.0, 1.0
                    elif "icon_size" in key or key in ("cursor_size", "size"):
                        low, high, step = 4.0, 256.0, 1.0
                    elif "duration" in key or key.endswith("_ms") or key == "delay_ms":
                        low, high, step = 0.0, 30000.0, 10.0
                    elif "radius" in key or "rounding" in key or "corner" in key:
                        low, high, step = 0.0, 160.0, 1.0
                    elif "width" in key or "thickness" in key or "padding" in key or "spacing" in key or "offset" in key or "margin" in key:
                        low, high, step = -128.0, 512.0, 1.0
                    elif "scale" in key or "magnification" in key:
                        low, high, step = 0.1, 4.0, 0.05
                    elif "weight" in key:
                        low, high, step = 100.0, 1000.0, 100.0
                    else:
                        span = max(100.0, abs(float(value)) * 4.0 + 10.0)
                        low, high, step = -span, span, 0.1 if isinstance(value, float) else 1.0
                    if isinstance(value, int):
                        low, high, step = int(low), int(high), max(1, int(step))
                    adjustment = Gtk.Adjustment.new(float(value), low, high, step, step * 10, 0)
                    widget = Gtk.SpinButton(
                        adjustment=adjustment, climb_rate=step,
                        digits=2 if isinstance(value, float) else 0
                    )
                    kind = "float" if isinstance(value, float) else "int"
                elif isinstance(value, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
                    widget = Gtk.ColorButton()
                    rgba = Gdk.RGBA()
                    rgba.parse(value)
                    widget.set_rgba(rgba)
                    widget.set_use_alpha(False)
                    kind = "color"
                elif isinstance(value, list):
                    widget = Gtk.Button(label=f"Edit list · {len(value)} items")
                    widget.set_halign(Gtk.Align.START)
                    self.property_list_values[path] = list(value)
                    widget.connect("clicked", self._edit_property_list, path)
                    kind = "list"
                else:
                    options = self._property_choices(path, value) if isinstance(value, str) else None
                    if options:
                        widget = Gtk.ComboBoxText()
                        for option in options:
                            widget.append(option, option.replace("_", " ").title())
                        widget.set_active_id(str(value))
                        kind = "choice"
                    else:
                        widget = Gtk.Entry()
                        widget.set_text(str(value))
                        kind = "string"
                widget.set_hexpand(True)
                self.property_grid.attach(widget, 1, display_row, 1, 1)
                self.property_widgets[path] = (widget, kind, value)
                self.property_rows[path] = (label, widget)
                display_row += 1
                if kind == "bool":
                    widget.connect("notify::active", lambda *_args: self._mark_dirty("properties"))
                elif kind in ("int", "float"):
                    widget.connect("value-changed", lambda *_args: self._mark_dirty("properties"))
                elif kind == "color":
                    widget.connect("color-set", lambda *_args: self._mark_dirty("properties"))
                elif kind == "choice":
                    widget.connect("changed", lambda *_args: self._mark_dirty("properties"))
            self.property_grid.show_all()
            self._filter_properties()

        def _edit_property_list(self, button, path):
            values = list(self.property_list_values.get(path, []))
            dialog = Gtk.Dialog(title=f"Edit {path}", transient_for=self.get_toplevel(), modal=True)
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.add_button("Save list", Gtk.ResponseType.OK)
            dialog.set_default_size(520, 420)
            area = dialog.get_content_area()
            area.set_spacing(8)
            area.set_border_width(12)
            hint = Gtk.Label(label="Edit each item, remove entries or add new ones. Values are parsed as JSON when possible; otherwise they remain text.")
            hint.set_xalign(0)
            hint.set_line_wrap(True)
            area.pack_start(hint, False, False, 0)
            scroller = Gtk.ScrolledWindow()
            scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            list_box = Gtk.ListBox()
            list_box.set_selection_mode(Gtk.SelectionMode.NONE)
            scroller.add(list_box)
            area.pack_start(scroller, True, True, 0)
            entries = []

            def add_item(value=""):
                row = Gtk.ListBoxRow()
                line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                entry = Gtk.Entry()
                if not isinstance(value, str):
                    entry.set_text(json.dumps(value, ensure_ascii=False))
                else:
                    entry.set_text(value)
                entry.set_hexpand(True)
                remove = Gtk.Button(label="Remove")
                remove.get_style_context().add_class("destructive-action")
                remove.connect("clicked", lambda *_: (list_box.remove(row), entries.remove(entry) if entry in entries else None))
                line.pack_start(entry, True, True, 0)
                line.pack_end(remove, False, False, 0)
                row.add(line)
                list_box.add(row)
                entries.append(entry)
                row.show_all()

            for value in values:
                add_item(value)
            add = Gtk.Button(label="＋ Add item")
            add.connect("clicked", lambda *_: add_item(""))
            area.pack_start(add, False, False, 0)
            dialog.show_all()
            response = dialog.run()
            if response == Gtk.ResponseType.OK:
                updated = []
                for entry in entries:
                    raw = entry.get_text()
                    try:
                        updated.append(json.loads(raw))
                    except json.JSONDecodeError:
                        updated.append(raw)
                self.property_list_values[path] = updated
                button.set_label(f"Edit list · {len(updated)} items")
                self._mark_dirty("properties")
            dialog.destroy()

        def _toml_value(self, value):
            if isinstance(value, bool):
                return "true" if value else "false"
            if isinstance(value, str):
                return json.dumps(value, ensure_ascii=False)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return repr(value)
            if isinstance(value, list):
                return "[" + ", ".join(self._toml_value(item) for item in value) + "]"
            if isinstance(value, dict):
                return "{ " + ", ".join(
                    f"{key} = {self._toml_value(item)}" for key, item in value.items()
                ) + " }"
            raise ThemeStudioError("Unsupported TOML value type.")

        def _property_values(self):
            values = {}
            for path, (widget, kind, original) in self.property_widgets.items():
                if kind == "bool":
                    value = widget.get_active()
                elif kind in ("int", "float"):
                    value = widget.get_value_as_int() if kind == "int" else widget.get_value()
                elif kind == "color":
                    rgba = widget.get_rgba()
                    value = "#{:02X}{:02X}{:02X}".format(
                        round(rgba.red * 255), round(rgba.green * 255), round(rgba.blue * 255)
                    )
                elif kind == "list":
                    value = self.property_list_values.get(path, [])
                elif kind == "choice":
                    value = widget.get_active_id() or str(original)
                else:
                    value = widget.get_text()
                values[path] = value
            return values

        def _set_document_path(self, document, path, value):
            parts = path.split(".")
            target = document
            for part in parts[:-1]:
                child = target.get(part)
                if not isinstance(child, dict):
                    child = {}
                    target[part] = child
                target = child
            target[parts[-1]] = value

        def save_properties(self, _button=None):
            if not getattr(self, "current_property_file", ""):
                self.status.set_text("Select a theme parameter file first.")
                return False
            try:
                values = self._property_values()
                suffix = self.current_property_file.lower().rsplit(".", 1)[-1]
                if suffix == "json":
                    document = json.loads(json.dumps(self._property_document))
                    for path, value in values.items():
                        self._set_document_path(document, path, value)
                    output = json.dumps(document, indent=2, ensure_ascii=False) + "\n"
                else:
                    lines = self._property_source.splitlines()
                    section = ""
                    pending = {path: self._toml_value(value) for path, value in values.items()}
                    for index, line in enumerate(lines):
                        header = re.match(r"^\s*\[([^]]+)\]\s*(?:#.*)?$", line)
                        if header:
                            section = header.group(1).strip()
                            continue
                        assignment = re.match(r"^(\s*)([A-Za-z0-9_-]+)(\s*=\s*)(.*?)(\s+#.*)?$", line)
                        if not assignment:
                            continue
                        key = assignment.group(2)
                        path = f"{section}.{key}" if section else key
                        if path in pending:
                            comment = assignment.group(5) or ""
                            lines[index] = assignment.group(1) + key + assignment.group(3) + pending[path] + comment
                    output = "\n".join(lines).rstrip() + "\n"
                saved = save_theme_file(self.theme_id, self.current_property_file, output)
                self._dirty_pages.discard("properties")
                self._property_source = output
                self._property_document = json.loads(output) if suffix == "json" else self._property_document
                self.status.set_text(f"Saved all visual parameters · backup created · {saved}")
                return True
            except (ThemeStudioError, OSError, ValueError, json.JSONDecodeError) as error:
                self.status.set_text(f"Parameter save failed: {error}")
                return False

        def _file_changed(self, combo):
            selected = combo.get_active_id()
            if not selected or selected == self.current_file:
                return
            if "files" in self._dirty_pages:
                combo.set_active_id(self.current_file)
                self.status.set_text("Apply or Cancel the edited theme file before opening another file.")
                return
            self.current_file = selected
            try:
                self._set_buffer(self.file_buffer, read_theme_file(self.theme_id, selected))
                self.status.set_text(f"Editing {selected}")
            except (ThemeStudioError, OSError) as error:
                self.status.set_text(str(error))

        def _current_text(self, buffer):
            start, end = buffer.get_bounds()
            return buffer.get_text(start, end, True)

        def save_file(self, _button=None):
            if not self.current_file:
                self.status.set_text("Select a theme file first.")
                return
            try:
                path = save_theme_file(self.theme_id, self.current_file, self._current_text(self.file_buffer))
                self._dirty_pages.discard("files")
                self.status.set_text(f"Saved {self.current_file} · backup created · {path}")
                return True
            except (ThemeStudioError, OSError) as error:
                self.status.set_text(f"Save failed: {error}")
                return False

        def _current_palette(self):
            updated = dict(self.palette)
            if "palette" in self._dirty_pages:
                try:
                    edited = json.loads(self._current_text(self.palette_buffer))
                except json.JSONDecodeError as error:
                    raise ThemeStudioError(f"Invalid palette JSON: {error}") from error
                if not isinstance(edited, dict):
                    raise ThemeStudioError("Palette editor expects a JSON object.")
                updated.update(edited)
            if "visual" in self._dirty_pages:
                for role, picker in self.color_buttons.items():
                    rgba = picker.get_rgba()
                    updated[role] = "#{:02X}{:02X}{:02X}".format(
                        round(rgba.red * 255), round(rgba.green * 255), round(rgba.blue * 255)
                    )
            return json.dumps(updated, indent=2, ensure_ascii=False)

        def save_palette(self, _button):
            try:
                saved = save_theme_palette(self.theme_id, self.mode, self._current_palette())
                self._dirty_pages.discard("visual")
                self._dirty_pages.discard("palette")
                self.palette = load_theme_palette(self.theme_id, self.mode)
                self.status.set_text(f"Palette saved · backup created · {saved}")
                return True
            except (ThemeStudioError, OSError) as error:
                self.status.set_text(f"Palette save failed: {error}")
                return False

        def cancel_changes(self, _button):
            self.load_selected()
            self.status.set_text("Cancelled · all unsaved visual, palette, parameter and file edits were discarded.")

        def apply_selected(self, _button):
            try:
                # Commit every edited editor, not only the currently visible tab.
                if "properties" in self._dirty_pages and not self.save_properties():
                    return
                if "files" in self._dirty_pages and not self.save_file():
                    return
                if {"visual", "palette"} & self._dirty_pages and not self.save_palette():
                    return
                result = apply_theme(self.theme_id, self.mode)
                from gtk_theme import apply_noctalia_theme
                apply_noctalia_theme(Gtk, Gdk)
                self._dirty_pages.clear()
                self.status.set_text(
                    "Theme applied successfully · GTK 3/4, Qt, Hyprland and Noctalia. "
                    + result.get("hyprland", "") + " " + result.get("qt_note", "") + " "
                    + result.get("restart_note", "") + " " + result.get("noctalia", "")
                )
            except (ThemeStudioError, OSError, ValueError) as error:
                self.status.set_text(f"Apply failed: {error}")

    return ThemeStudioPage()

