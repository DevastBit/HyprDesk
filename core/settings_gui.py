from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from module_manager import ModuleManager, ModuleError, load_global_settings, save_global_settings


def main(root: Path) -> int:
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk, Gdk, GLib
    except (ImportError, ValueError):
        print("HyprDesk Settings requires GTK 3 introspection (python-gobject).", file=sys.stderr)
        return 2

    from gtk_theme import apply_noctalia_theme
    apply_noctalia_theme(Gtk, Gdk)
    manager = ModuleManager(root)

    css = b"""
    .hd-root { background-color: @theme_bg_color; }
    .hd-sidebar { background-color: alpha(@theme_fg_color, 0.035); border-right: 1px solid alpha(@theme_fg_color, 0.10); }
    .hd-nav { border-radius: 9px; padding: 8px 10px; }
    .hd-nav:selected { background-color: alpha(@theme_selected_bg_color, 0.20); }
    .hd-card { background-color: alpha(@theme_fg_color, 0.045); border: 1px solid alpha(@theme_fg_color, 0.10); border-radius: 12px; padding: 16px; }
    .hd-muted { color: alpha(@theme_fg_color, 0.68); }
    .hd-page-title { font-size: 22px; font-weight: 700; }
    .hd-section { font-size: 14px; font-weight: 700; }
    """
    provider = Gtk.CssProvider()
    provider.load_from_data(css)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )

    pages = [
        ("overview", "Overview", "view-grid-symbolic", "Your desktop at a glance"),
        ("modules", "Modules", "view-list-symbolic", "Install, enable and configure HyprDesk modules"),
        ("keybinds", "Keybinds", "preferences-desktop-keyboard-shortcuts", "Visual Hyprland shortcut editor"),
        ("windows", "Windows & Workspaces", "view-fullscreen-symbolic", "Manage windows, workspaces and layouts"),
        ("utilities", "Desktop Tools", "applications-utilities-symbolic", "Clipboard and screenshot utilities"),
        ("appearance", "Appearance", "preferences-desktop-theme", "HyprDesk appearance and Noctalia integration"),
        ("preferences", "Preferences", "emblem-system-symbolic", "Application behavior and preferences"),
    ]

    class SettingsWindow(Gtk.Window):
        def __init__(self):
            super().__init__(title="HyprDesk")
            self.set_default_size(1120, 740)
            self.set_position(Gtk.WindowPosition.CENTER)
            self.connect("destroy", Gtk.main_quit)
            self.connect("map-event", self.schedule_startup_window_mode)

            root_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
            root_box.get_style_context().add_class("hd-root")
            self.add(root_box)

            sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            sidebar.set_size_request(246, -1)
            sidebar.set_border_width(18)
            sidebar.get_style_context().add_class("hd-sidebar")
            root_box.pack_start(sidebar, False, False, 0)

            brand = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            brand_icon = Gtk.Image.new_from_icon_name("preferences-system", Gtk.IconSize.DIALOG)
            brand.pack_start(brand_icon, False, False, 0)
            brand_text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            brand_name = Gtk.Label()
            brand_name.set_markup("<b>HyprDesk</b>")
            brand_name.set_xalign(0)
            brand_sub = Gtk.Label(label="System Settings")
            brand_sub.get_style_context().add_class("hd-muted")
            brand_sub.set_xalign(0)
            brand_text.pack_start(brand_name, False, False, 0)
            brand_text.pack_start(brand_sub, False, False, 0)
            brand.pack_start(brand_text, True, True, 0)
            sidebar.pack_start(brand, False, False, 8)

            self.search = Gtk.SearchEntry()
            self.search.set_placeholder_text("Search settings")
            self.search.connect("search-changed", self.filter_navigation)
            sidebar.pack_start(self.search, False, False, 4)

            self.nav = Gtk.ListBox()
            self.nav.set_selection_mode(Gtk.SelectionMode.SINGLE)
            self.nav.set_activate_on_single_click(True)
            self.nav.connect("row-selected", self.on_navigation)
            sidebar.pack_start(self.nav, True, True, 0)
            self.nav_rows = {}
            self.nav_search = {}
            for page_id, label, icon, _description in pages:
                row = Gtk.ListBoxRow()
                row.get_style_context().add_class("hd-nav")
                line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
                image = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.BUTTON)
                image.set_pixel_size(18)
                text = Gtk.Label(label=label)
                text.set_xalign(0)
                line.pack_start(image, False, False, 0)
                line.pack_start(text, True, True, 0)
                row.add(line)
                row.set_name(page_id)
                self.nav_search[page_id] = label.casefold()
                self.nav.add(row)
                self.nav_rows[page_id] = row

            sidebar_note = Gtk.Label(label="Hyprland  ·  Noctalia")
            sidebar_note.get_style_context().add_class("hd-muted")
            sidebar_note.set_xalign(0)
            sidebar.pack_end(sidebar_note, False, False, 4)

            content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            content.set_border_width(26)
            root_box.pack_start(content, True, True, 0)

            header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            self.page_title = Gtk.Label()
            self.page_title.set_xalign(0)
            self.page_title.get_style_context().add_class("hd-page-title")
            header.pack_start(self.page_title, True, True, 0)
            refresh = Gtk.Button.new_from_icon_name("view-refresh-symbolic", Gtk.IconSize.BUTTON)
            refresh.set_tooltip_text("Refresh module status")
            refresh.connect("clicked", lambda *_: self.populate_modules())
            header.pack_end(refresh, False, False, 0)
            content.pack_start(header, False, False, 0)
            self.page_description = Gtk.Label()
            self.page_description.set_xalign(0)
            self.page_description.get_style_context().add_class("hd-muted")
            self.page_description.set_margin_bottom(20)
            content.pack_start(self.page_description, False, False, 0)

            self.stack = Gtk.Stack()
            self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
            self.stack.set_transition_duration(140)
            content.pack_start(self.stack, True, True, 0)

            self.build_overview()
            self.build_modules()
            self.build_tool_page("keybinds", "Visual Keybind Manager",
                "Inspect, add, edit and safely override Hyprland shortcuts.",
                "keybinds", "Open Keybind Manager", "The editor shows live Hyprland bindings and keeps managed changes reversible.")
            self.build_tool_page("windows", "Window & Workspace Manager",
                "Control windows, workspaces and runtime layouts from one place.",
                "windows", "Open Window Manager", "Includes focus, move, float, maximize, pin, minimize/restore and workspace tools.")
            self.build_tool_page("utilities", "Desktop Utilities",
                "Useful Wayland tools without a resident background service.",
                "utilities", "Open Desktop Tools", "Clipboard operations and full-screen or region screenshots are available on demand.")
            self.build_appearance()
            self.build_preferences()

            self.nav.select_row(self.nav_rows["overview"])
            self.show_all()

        def card(self, title, description, icon="applications-system-symbolic"):
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
            box.get_style_context().add_class("hd-card")
            image = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.DIALOG)
            image.set_pixel_size(30)
            box.pack_start(image, False, False, 0)
            column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
            heading = Gtk.Label()
            heading.set_markup("<b>" + GLib.markup_escape_text(title) + "</b>")
            heading.set_xalign(0)
            detail = Gtk.Label(label=description)
            detail.set_xalign(0)
            detail.set_line_wrap(True)
            detail.get_style_context().add_class("hd-muted")
            column.pack_start(heading, False, False, 0)
            column.pack_start(detail, False, False, 0)
            box.pack_start(column, True, True, 0)
            return box

        def page_box(self):
            page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
            return page

        def build_overview(self):
            page = self.page_box()
            intro = self.card("Welcome to HyprDesk",
                "A focused control center for Hyprland tools. Noctalia remains your shell; HyprDesk brings your desktop management tools together.",
                "preferences-system-symbolic")
            page.pack_start(intro, False, False, 0)
            self.overview_stats = Gtk.Label(label="Loading module status…")
            self.overview_stats.set_xalign(0)
            self.overview_stats.get_style_context().add_class("hd-muted")
            page.pack_start(self.overview_stats, False, False, 4)
            section = Gtk.Label(label="Quick access")
            section.set_xalign(0)
            section.get_style_context().add_class("hd-section")
            page.pack_start(section, False, False, 4)
            grid = Gtk.Grid()
            grid.set_column_spacing(12)
            grid.set_row_spacing(12)
            quick = [
                ("Visual Keybinds", "Edit keyboard shortcuts", "keybinds", "preferences-desktop-keyboard-shortcuts"),
                ("Windows & Workspaces", "Arrange your desktop", "windows", "view-fullscreen-symbolic"),
                ("Desktop Tools", "Clipboard and screenshots", "utilities", "applications-utilities-symbolic"),
                ("Manage Modules", "Enable and configure tools", "modules", "view-list-symbolic"),
            ]
            for index, (title, detail, target, icon) in enumerate(quick):
                button = Gtk.Button()
                button.set_relief(Gtk.ReliefStyle.NONE)
                button.add(self.card(title, detail, icon))
                button.connect("clicked", lambda _b, name=target: self.select_page(name))
                grid.attach(button, index % 2, index // 2, 1, 1)
            page.pack_start(grid, False, False, 0)
            self.stack.add_named(page, "overview")
            self.update_overview()

        def build_modules(self):
            page = self.page_box()
            self.module_list = Gtk.ListBox()
            self.module_list.set_selection_mode(Gtk.SelectionMode.NONE)
            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scroll.add(self.module_list)
            page.pack_start(scroll, True, True, 0)
            self.stack.add_named(page, "modules")
            self.populate_modules()

        def populate_modules(self):
            if not hasattr(self, "module_list"):
                return
            for child in self.module_list.get_children():
                self.module_list.remove(child)
            try:
                modules = manager.status()
            except ModuleError as error:
                self.module_list.add(Gtk.Label(label=str(error)))
                self.show_all()
                return
            if not modules:
                self.module_list.add(Gtk.Label(label="No modules are registered yet."))
            categories = {}
            for module_id, info in modules.items():
                categories.setdefault(info["category"], []).append((module_id, info))
            for category, entries in categories.items():
                heading = Gtk.Label()
                heading.set_markup("<b>" + GLib.markup_escape_text(category) + "</b>")
                heading.set_xalign(0)
                heading.set_margin_top(12)
                heading.set_margin_bottom(6)
                self.module_list.add(heading)
                for module_id, info in entries:
                    row = Gtk.ListBoxRow()
                    line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
                    line.set_border_width(14)
                    details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                    name = Gtk.Label()
                    name.set_markup("<b>" + GLib.markup_escape_text(info["name"]) + "</b>")
                    name.set_xalign(0)
                    desc = Gtk.Label(label=info["description"])
                    desc.set_xalign(0)
                    desc.set_line_wrap(True)
                    desc.get_style_context().add_class("hd-muted")
                    details.pack_start(name, False, False, 0)
                    details.pack_start(desc, False, False, 0)
                    line.pack_start(details, True, True, 0)
                    configure = Gtk.Button(label="Configure")
                    configure.connect("clicked", self.configure_module, module_id)
                    line.pack_end(configure, False, False, 0)
                    toggle = Gtk.Switch()
                    toggle.set_active(info["enabled"])
                    toggle.connect("notify::active", self.toggle_module, module_id)
                    line.pack_end(toggle, False, False, 0)
                    row.add(line)
                    self.module_list.add(row)
            self.update_overview()
            self.show_all()

        def build_tool_page(self, page_id, title, description, command, button_label, detail):
            page = self.page_box()
            page.pack_start(self.card(title, description, "applications-system-symbolic"), False, False, 0)
            page.pack_start(self.card("Included capabilities", detail, "view-list-symbolic"), False, False, 0)
            button = Gtk.Button(label=button_label)
            button.set_halign(Gtk.Align.START)
            button.connect("clicked", self.launch_tool, command)
            page.pack_start(button, False, False, 4)
            self.stack.add_named(page, page_id)

        def build_appearance(self):
            page = self.page_box()
            page.pack_start(self.card("Noctalia theme integration",
                "HyprDesk GTK tools read the active Noctalia palette and follow its colors. No Noctalia configuration files are modified.",
                "preferences-desktop-theme"), False, False, 0)
            page.pack_start(self.card("Appearance preferences",
                "Choose HyprDesk's accent and compactness in Preferences. System theme mode follows the desktop where supported.",
                "applications-graphics-symbolic"), False, False, 0)
            self.stack.add_named(page, "appearance")

        def build_preferences(self):
            page = self.page_box()
            page.pack_start(self.card("General preferences",
                "Control HyprDesk appearance, confirmation prompts, rollback behavior and optional background services.",
                "emblem-system-symbolic"), False, False, 0)
            button = Gtk.Button(label="Open Preferences")
            button.set_halign(Gtk.Align.START)
            button.connect("clicked", self.open_preferences)
            page.pack_start(button, False, False, 0)
            self.stack.add_named(page, "preferences")

        def update_overview(self):
            try:
                modules = manager.status()
                enabled = sum(1 for item in modules.values() if item["enabled"])
                self.overview_stats.set_text(f"{len(modules)} modules available  ·  {enabled} enabled")
            except (ModuleError, AttributeError):
                if hasattr(self, "overview_stats"):
                    self.overview_stats.set_text("Module status is currently unavailable.")

        def select_page(self, page_id):
            self.nav.select_row(self.nav_rows[page_id])

        def on_navigation(self, _list, row):
            if row is None:
                return
            page_id = row.get_name()
            self.stack.set_visible_child_name(page_id)
            label = next((entry[1] for entry in pages if entry[0] == page_id), "HyprDesk")
            description = next((entry[3] for entry in pages if entry[0] == page_id), "")
            self.page_title.set_text(label)
            self.page_description.set_text(description)
            if page_id == "modules":
                self.populate_modules()

        def filter_navigation(self, entry):
            query = entry.get_text().strip().casefold()
            selected = self.nav.get_selected_row()
            for row in self.nav.get_children():
                visible = not query or query in self.nav_search.get(row.get_name(), "")
                row.set_visible(visible)
            if query:
                match = next((row for row in self.nav.get_children() if row.get_visible()), None)
                if match:
                    self.nav.select_row(match)
            elif selected and not selected.get_visible():
                self.nav.select_row(self.nav_rows["overview"])

        def launch_tool(self, _button, command):
            try:
                subprocess.Popen(["hyprdesk", command], start_new_session=True)
            except OSError as error:
                self.show_error("Could not launch " + command, error)

        def toggle_module(self, widget, _property, module_id):
            try:
                if widget.get_active():
                    manager.enable(module_id)
                else:
                    manager.disable(module_id)
            except ModuleError as error:
                self.show_error("Module operation failed", error)
                self.populate_modules()

        def configure_module(self, _button, module_id):
            schema = manager.module_schema(module_id)
            if not schema:
                try:
                    from module_manager import open_editor
                    open_editor(manager.configure(module_id))
                except ModuleError as error:
                    self.show_error("Could not open module settings", error)
                return
            try:
                values = manager.load_module_settings(module_id)
            except ModuleError as error:
                self.show_error("Could not read module settings", error)
                return
            dialog = Gtk.Dialog(title=f"{module_id} Settings", transient_for=self, flags=Gtk.DialogFlags.MODAL)
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.add_button("Save", Gtk.ResponseType.OK)
            dialog.set_default_size(460, 360)
            area = dialog.get_content_area()
            area.set_border_width(18)
            area.set_spacing(12)
            controls = {}
            for item in schema:
                key = item["key"]
                label = Gtk.Label(label=item.get("label", key.replace("_", " ").title()))
                label.set_xalign(0)
                area.pack_start(label, False, False, 0)
                kind = item["type"]
                if kind == "boolean":
                    control = Gtk.CheckButton()
                    control.set_active(bool(values[key]))
                elif kind == "integer":
                    lower, upper = int(item.get("min", 0)), int(item.get("max", 100))
                    adjustment = Gtk.Adjustment(value=int(values[key]), lower=lower, upper=upper, step_increment=int(item.get("step", 1)), page_increment=int(item.get("step", 1)) * 10)
                    control = Gtk.SpinButton(adjustment=adjustment, climb_rate=1, digits=0)
                elif kind == "choice":
                    control = Gtk.ComboBoxText()
                    for choice in item.get("choices", []):
                        control.append(str(choice), str(choice).replace("_", " ").title())
                    control.set_active_id(str(values[key]))
                elif kind == "string":
                    control = Gtk.Entry()
                    control.set_text(str(values[key]))
                else:
                    continue
                controls[key] = control
                area.pack_start(control, False, False, 0)
                if item.get("description"):
                    hint = Gtk.Label(label=item["description"])
                    hint.set_xalign(0)
                    hint.set_line_wrap(True)
                    area.pack_start(hint, False, False, 0)
            dialog.show_all()
            response = dialog.run()
            if response == Gtk.ResponseType.OK:
                updated = {}
                for item in schema:
                    key = item["key"]
                    control = controls[key]
                    if item["type"] == "boolean":
                        updated[key] = control.get_active()
                    elif item["type"] == "integer":
                        updated[key] = control.get_value_as_int()
                    elif item["type"] == "choice":
                        updated[key] = control.get_active_id()
                    else:
                        updated[key] = control.get_text()
                try:
                    manager.update_module_settings(module_id, updated)
                    self.show_info("Settings saved", "The module settings were saved and applied.")
                except ModuleError as error:
                    self.show_error("Could not save module settings", error)
            dialog.destroy()

        def schedule_startup_window_mode(self, _window, _event):
            # Hyprland may publish the client shortly after GTK maps the window.
            self._startup_mode_attempts = 0
            GLib.timeout_add(75, self.apply_startup_window_mode)
            return False

        def apply_startup_window_mode(self):
            self._startup_mode_attempts += 1
            try:
                settings = load_global_settings()
                mode = settings["window"]["startup_mode"]
                result = subprocess.run(
                    ["hyprctl", "-j", "clients"],
                    check=True, capture_output=True, text=True, timeout=2,
                )
                import json
                clients = json.loads(result.stdout)
                own_pid = os.getpid()
                client = next(
                    (item for item in clients if item.get("pid") == own_pid),
                    None,
                )
                # Keep a title fallback for launchers that wrap the GUI process.
                if client is None:
                    client = next(
                        (item for item in clients
                         if item.get("title") == "HyprDesk"
                         or item.get("initialTitle") == "HyprDesk"),
                        None,
                    )
                if client and client.get("address"):
                    action = "enable" if mode == "floating" else "disable"
                    dispatcher = (
                        "hl.dsp.window.float({ "
                        f'window = "address:{client["address"]}", '
                        f'action = "{action}" '
                        "})"
                    )
                    applied = subprocess.run(
                        ["hyprctl", "dispatch", dispatcher],
                        check=False, capture_output=True, text=True, timeout=2,
                    )
                    if applied.returncode == 0:
                        return False
                    detail = (applied.stderr or applied.stdout or "").strip()
                    raise subprocess.SubprocessError(
                        detail or f"Hyprland rejected window mode dispatcher (exit {applied.returncode})"
                    )
            except (ModuleError, OSError, subprocess.SubprocessError, ValueError, KeyError) as error:
                if self._startup_mode_attempts >= 20:
                    print(f"HyprDesk: could not apply startup window mode: {error}", file=sys.stderr)
            if self._startup_mode_attempts < 20:
                return True
            print(
                "HyprDesk: its Hyprland client was not found; startup window mode was not applied.",
                file=sys.stderr,
            )
            return False

        def open_preferences(self, _button):
            try:
                settings = load_global_settings()
            except ModuleError as error:
                self.show_error("Could not read preferences", error)
                return
            dialog = Gtk.Dialog(title="HyprDesk Preferences", transient_for=self, flags=Gtk.DialogFlags.MODAL)
            dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
            dialog.add_button("Save", Gtk.ResponseType.OK)
            dialog.set_default_size(500, 500)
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
            window_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            window_label = Gtk.Label(label="Window mode when opening HyprDesk")
            window_label.set_xalign(0)
            window_row.pack_start(window_label, True, True, 0)
            window_mode = Gtk.ComboBoxText()
            window_mode.append("floating", "Floating (default)")
            window_mode.append("tiled", "Tiled")
            window_mode.set_active_id(settings["window"]["startup_mode"])
            window_row.pack_end(window_mode, False, False, 0)
            area.pack_start(window_row, False, False, 0)
            window_hint = Gtk.Label(label="Floating opens HyprDesk as a movable, resizable window. Tiled lets Hyprland place it in the current layout.")
            window_hint.set_xalign(0)
            window_hint.set_line_wrap(True)
            window_hint.get_style_context().add_class("hd-muted")
            area.pack_start(window_hint, False, False, 0)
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
                settings["window"]["startup_mode"] = window_mode.get_active_id() or "floating"
                try:
                    save_global_settings(settings)
                except ModuleError as error:
                    self.show_error("Could not save preferences", error)
            dialog.destroy()

        def show_error(self, heading, error):
            dialog = Gtk.MessageDialog(transient_for=self, flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.CLOSE, text=heading)
            dialog.format_secondary_text(str(error))
            dialog.run()
            dialog.destroy()

        def show_info(self, heading, message):
            dialog = Gtk.MessageDialog(transient_for=self, flags=Gtk.DialogFlags.MODAL,
                message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.OK, text=heading)
            dialog.format_secondary_text(message)
            dialog.run()
            dialog.destroy()

    window = SettingsWindow()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]).resolve()))
