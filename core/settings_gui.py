from __future__ import annotations

import os
import tomllib
import sys
from pathlib import Path

from module_manager import ModuleManager, ModuleError, load_global_settings, save_global_settings
from window_policy import install_floating_policy


def main(root: Path, initial_page: str = "overview") -> int:
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk, Gdk, GLib
    except (ImportError, ValueError):
        print("HyprDesk Settings requires GTK 3 introspection (python-gobject).", file=sys.stderr)
        return 2

    from gtk_theme import apply_noctalia_theme, load_noctalia_palette, watch_noctalia_theme
    apply_noctalia_theme(Gtk, Gdk)
    watch_noctalia_theme(Gtk, Gdk, GLib)
    install_floating_policy(Gtk, GLib)
    manager = ModuleManager(root)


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
            self.set_decorated(False)
            self.set_name("hyprdesk-settings")

            root_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
            self.root_box = root_box
            try:
                if load_global_settings()["appearance"]["compact_mode"]:
                    root_box.get_style_context().add_class("hd-compact")
            except ModuleError:
                pass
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
            self.search.set_name("hd-search")
            self.search.set_placeholder_text("Search settings")
            self.search.connect("search-changed", self.filter_navigation)
            sidebar.pack_start(self.search, False, False, 4)

            self.nav = Gtk.ListBox()
            self.nav.set_name("hd-navigation")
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
            content.get_style_context().add_class("hd-content")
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
            refresh.set_tooltip_text("Refresh module status")
            header.pack_end(refresh, False, False, 0)
            close_button = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.BUTTON)
            close_button.set_tooltip_text("Close HyprDesk")
            close_button.get_style_context().add_class("destructive-action")
            close_button.connect("clicked", lambda *_: self.destroy())
            header.pack_end(close_button, False, False, 0)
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

            self.nav.select_row(self.nav_rows.get(initial_page, self.nav_rows["overview"]))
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
            if command == "keybinds":
                from embedded_pages import create_keybind_page
                embedded = create_keybind_page(Gtk, Gdk, GLib)
            elif command == "windows":
                from embedded_pages import create_window_page
                embedded = create_window_page(Gtk, Gdk, GLib)
            elif command == "utilities":
                from embedded_pages import create_utilities_page
                embedded = create_utilities_page(Gtk, Gdk, GLib)
            else:
                raise RuntimeError(f"Unknown embedded HyprDesk page: {command}")
            page.pack_start(embedded, True, True, 0)
            self.stack.add_named(page, page_id)
            if page_id in ("keybinds", "windows"):
                GLib.idle_add(embedded.refresh)
            elif page_id == "utilities":
                GLib.idle_add(embedded.read_clipboard)

        def build_appearance(self):
            page = self.page_box()
            page.pack_start(self.card("Noctalia is the source of truth",
                "The Noctalia plugin reads the active palette through Noctalia's runtime API. HyprDesk consumes those exact color roles; it does not set GTK's desktop theme, dark-mode preference or accent.",
                "preferences-desktop-theme"), False, False, 0)
            palette = load_noctalia_palette()
            if palette:
                status = (
                    "Active palette loaded  ·  "
                    f"Surface {palette['surface']}  ·  Primary {palette['primary']}  ·  "
                    f"Text {palette['on_surface']}  ·  Outline {palette['outline_variant']}"
                )
                page.pack_start(self.card("Current Noctalia palette", status, "palette-symbolic"), False, False, 0)
            else:
                page.pack_start(self.card("Palette not synchronized yet",
                    "Open HyprDesk from its Noctalia panel. The panel synchronizes the live Noctalia API colors before launching this window.",
                    "view-refresh-symbolic"), False, False, 0)
            self.stack.add_named(page, "appearance")

        def build_preferences(self):
            page = self.page_box()
            try:
                settings = load_global_settings()
            except ModuleError as error:
                page.pack_start(self.card("Preferences unavailable", str(error)), False, False, 0)
                self.stack.add_named(page, "preferences")
                return

            page.pack_start(self.card("General preferences",
                "These settings are edited directly in HyprDesk. No secondary settings window is opened.",
                "emblem-system-symbolic"), False, False, 0)
            self.compact_preference = Gtk.CheckButton(label="Compact settings layout")
            self.compact_preference.set_active(settings["appearance"]["compact_mode"])
            page.pack_start(self.compact_preference, False, False, 0)
            self.confirm_preference = Gtk.CheckButton(label="Confirm module enable and disable actions")
            self.confirm_preference.set_active(settings["behavior"]["confirm_module_changes"])
            page.pack_start(self.confirm_preference, False, False, 0)
            self.restore_preference = Gtk.CheckButton(label="Restore managed changes when removing modules")
            self.restore_preference.set_active(settings["behavior"]["restore_previous_state_on_uninstall"])
            page.pack_start(self.restore_preference, False, False, 0)
            save = Gtk.Button(label="Save preferences")
            save.set_halign(Gtk.Align.START)
            save.connect("clicked", self.save_preferences)
            page.pack_start(save, False, False, 8)
            self.stack.add_named(page, "preferences")

        def save_preferences(self, _button):
            try:
                settings = load_global_settings()
                settings["appearance"]["compact_mode"] = self.compact_preference.get_active()
                settings["behavior"]["confirm_module_changes"] = self.confirm_preference.get_active()
                settings["behavior"]["restore_previous_state_on_uninstall"] = self.restore_preference.get_active()
                settings["window"]["startup_mode"] = "floating"
                save_global_settings(settings)
                if settings["appearance"]["compact_mode"]:
                    self.root_box.get_style_context().add_class("hd-compact")
                else:
                    self.root_box.get_style_context().remove_class("hd-compact")
                self.show_info("Preferences saved", "Your preferences have been saved.")
            except ModuleError as error:
                self.show_error("Could not save preferences", error)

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

        def toggle_module(self, widget, _property, module_id):
            if getattr(self, "_reverting_module_switch", False):
                return
            enabled = widget.get_active()
            try:
                preferences = load_global_settings()
                if preferences["behavior"]["confirm_module_changes"]:
                    action = "enable" if enabled else "disable"
                    dialog = Gtk.MessageDialog(
                        transient_for=self,
                        flags=Gtk.DialogFlags.MODAL,
                        message_type=Gtk.MessageType.QUESTION,
                        buttons=Gtk.ButtonsType.YES_NO,
                        text=f"{'Enable' if enabled else 'Disable'} {module_id}?",
                    )
                    dialog.format_secondary_text(
                        "This will apply the module's changes to your Hyprland/Noctalia configuration."
                    )
                    response = dialog.run()
                    dialog.destroy()
                    if response != Gtk.ResponseType.YES:
                        self._reverting_module_switch = True
                        widget.set_active(not enabled)
                        self._reverting_module_switch = False
                        return
                if enabled:
                    manager.enable(module_id)
                else:
                    manager.disable(module_id)
            except ModuleError as error:
                self.show_error("Module operation failed", error)
                self._reverting_module_switch = True
                widget.set_active(not enabled)
                self._reverting_module_switch = False
                self.populate_modules()

        def configure_module(self, _button, module_id):
            schema = manager.module_schema(module_id)
            if not schema:
                try:
                    config_path = manager.configure(module_id)
                    config_text = config_path.read_text(encoding="utf-8")
                except (ModuleError, OSError) as error:
                    self.show_error("Could not read module settings", error)
                    return

                editor_page = self.page_box()
                editor_page.pack_start(self.card(
                    f"{module_id} configuration",
                    "Edit this module's TOML configuration directly inside HyprDesk. The file is validated before saving.",
                    "text-x-generic-symbolic",
                ), False, False, 0)
                editor = Gtk.TextView()
                editor.set_monospace(True)
                editor.set_wrap_mode(Gtk.WrapMode.NONE)
                editor.get_buffer().set_text(config_text)
                editor_scroll = Gtk.ScrolledWindow()
                editor_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
                editor_scroll.add(editor)
                editor_page.pack_start(editor_scroll, True, True, 0)
                editor_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                cancel = Gtk.Button(label="Back to modules")
                cancel.connect("clicked", lambda *_: self.select_page("modules"))
                save = Gtk.Button(label="Save configuration")
                save.get_style_context().add_class("suggested-action")
                def save_config(_button):
                    start, end = editor.get_buffer().get_bounds()
                    content = editor.get_buffer().get_text(start, end, True)
                    try:
                        tomllib.loads(content)
                        config_path.write_text(content, encoding="utf-8")
                        self.show_info("Configuration saved", f"{module_id} configuration was saved.")
                    except (tomllib.TOMLDecodeError, OSError) as error:
                        self.show_error("Could not save module configuration", error)
                save.connect("clicked", save_config)
                editor_actions.pack_start(cancel, False, False, 0)
                editor_actions.pack_end(save, False, False, 0)
                editor_page.pack_start(editor_actions, False, False, 0)
                existing = self.stack.get_child_by_name("module-config")
                if existing is not None:
                    self.stack.remove(existing)
                self.stack.add_named(editor_page, "module-config")
                self.stack.set_visible_child_name("module-config")
                self.page_title.set_text(f"{module_id} Configuration")
                self.page_description.set_text("Module configuration editor")
                editor_page.show_all()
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
            theme_note = Gtk.Label(label="Theme and accent are controlled by Noctalia and are not overridden here.")
            theme_note.set_xalign(0)
            theme_note.set_line_wrap(True)
            theme_note.get_style_context().add_class("hd-muted")
            area.pack_start(theme_note, False, False, 0)
            compact = Gtk.CheckButton(label="Compact settings layout")
            compact.set_active(settings["appearance"]["compact_mode"])
            area.pack_start(compact, False, False, 0)
            confirm = Gtk.CheckButton(label="Confirm module enable and disable actions")
            confirm.set_active(settings["behavior"]["confirm_module_changes"])
            area.pack_start(confirm, False, False, 0)
            restore = Gtk.CheckButton(label="Restore managed changes when removing modules")
            restore.set_active(settings["behavior"]["restore_previous_state_on_uninstall"])
            area.pack_start(restore, False, False, 0)
            note = Gtk.Label(label="All HyprDesk windows and dialogs always open floating and can be moved or resized independently.")
            note.set_xalign(0)
            note.set_line_wrap(True)
            note.get_style_context().add_class("hd-muted")
            area.pack_start(note, False, False, 0)
            dialog.show_all()
            response = dialog.run()
            if response == Gtk.ResponseType.OK:
                settings["appearance"]["compact_mode"] = compact.get_active()
                settings["behavior"]["confirm_module_changes"] = confirm.get_active()
                settings["behavior"]["restore_previous_state_on_uninstall"] = restore.get_active()
                settings["window"]["startup_mode"] = "floating"
                try:
                    save_global_settings(settings)
                    if settings["appearance"]["compact_mode"]:
                        self.root_box.get_style_context().add_class("hd-compact")
                    else:
                        self.root_box.get_style_context().remove_class("hd-compact")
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
