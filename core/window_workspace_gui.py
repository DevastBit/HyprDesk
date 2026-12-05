from __future__ import annotations

import sys

from module_manager import ModuleError
from window_workspace import (
    adjust_split_ratio,
    close_window,
    create_workspace,
    current_layout,
    focus_window,
    focus_workspace,
    list_monitors,
    list_windows,
    list_workspaces,
    minimize_window,
    restore_all_minimized,
    restore_window,
    set_layout,
    move_window,
    move_workspace_to_monitor,
    rename_workspace,
    toggle_floating,
    toggle_fullscreen,
    toggle_pin,
)


def main() -> int:
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk, GLib, Gdk
    except (ImportError, ValueError):
        print("Window and Workspace Manager requires GTK 3 introspection.", file=sys.stderr)
        return 2

    from gtk_theme import apply_noctalia_theme

    apply_noctalia_theme(Gtk, Gdk)
    from window_policy import install_floating_policy
    install_floating_policy(Gtk, GLib)

    class WindowWorkspaceWindow(Gtk.Window):
        def __init__(self):
            super().__init__(title="HyprDesk — Windows and Workspaces")
            self.set_default_size(1040, 680)
            self.set_border_width(12)
            self.connect("destroy", Gtk.main_quit)
            self.set_decorated(False)
            self.windows: list[dict] = []
            self.workspaces: list[dict] = []

            root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            self.add(root)
            toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            refresh = Gtk.Button(label="Refresh")
            refresh.connect("clicked", lambda *_: self.refresh())
            toolbar.pack_start(refresh, False, False, 0)
            close_button = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.BUTTON)
            close_button.set_tooltip_text("Close Window Manager")
            close_button.get_style_context().add_class("destructive-action")
            close_button.connect("clicked", lambda *_: self.destroy())
            toolbar.pack_end(close_button, False, False, 0)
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

            footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.status = Gtk.Label(label="Live data is read from Hyprland when refreshed.")
            self.status.set_xalign(0)
            footer.pack_start(self.status, True, True, 0)
            close = Gtk.Button(label="Close")
            close.connect("clicked", lambda *_: self.destroy())
            footer.pack_end(close, False, False, 0)
            root.pack_start(footer, False, False, 0)
            self.refresh()

        def show_error(self, error):
            dialog = Gtk.MessageDialog(
                transient_for=self, flags=Gtk.DialogFlags.MODAL,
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
                transient_for=self, flags=Gtk.DialogFlags.MODAL,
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
            dialog = Gtk.Dialog(title="Move window", transient_for=self, flags=Gtk.DialogFlags.MODAL)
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
            dialog = Gtk.Dialog(title="Create workspace", transient_for=self, flags=Gtk.DialogFlags.MODAL)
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
            dialog = Gtk.Dialog(title="Rename workspace", transient_for=self, flags=Gtk.DialogFlags.MODAL)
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
            dialog = Gtk.Dialog(title="Move workspace to monitor", transient_for=self, flags=Gtk.DialogFlags.MODAL)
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

    window = WindowWorkspaceWindow()
    window.show_all()
    Gtk.main()
    return 0
