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

    # Show a branded loader immediately, before theme discovery, compositor
    # policy setup and construction of the first settings page.
    splash = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
    splash.set_title("HyprDesk")
    splash.set_decorated(False)
    splash.set_resizable(False)
    splash.set_position(Gtk.WindowPosition.CENTER)
    splash.set_default_size(360, 156)
    splash.set_keep_above(True)
    splash_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    splash_box.set_border_width(22)
    splash_title = Gtk.Label()
    splash_title.set_markup("<b>HyprDesk</b>")
    splash_title.set_xalign(0.5)
    splash_subtitle = Gtk.Label(label="Preparing your desktop controls…")
    splash_subtitle.get_style_context().add_class("hd-muted")
    splash_spinner = Gtk.Spinner()
    splash_spinner.start()
    splash_box.pack_start(splash_title, False, False, 0)
    splash_box.pack_start(splash_subtitle, False, False, 0)
    splash_box.pack_start(splash_spinner, False, False, 0)
    splash.add(splash_box)
    splash.show_all()
    while Gtk.events_pending():
        Gtk.main_iteration_do(False)

    from gtk_theme import apply_noctalia_theme, load_noctalia_palette, watch_noctalia_theme
    apply_noctalia_theme(Gtk, Gdk)
    watch_noctalia_theme(Gtk, Gdk, GLib)
    install_floating_policy(Gtk, GLib)
    manager = ModuleManager(root)


    pages = [
        ("overview", "Overview", "view-grid-symbolic", "Your desktop at a glance"),
        ("hyprland", "Hyprland", "preferences-system-symbolic", "Edit, validate, back up and apply Hyprland Lua configuration"),
        ("displays", "Displays", "video-display-symbolic", "Resolution, refresh rate, scale, rotation and color settings"),
        ("input", "Input", "input-mouse-symbolic", "Keyboard repeat, pointer and touchpad settings"),
        ("device-profiles", "Device Profiles", "input-keyboard-symbolic", "Per-keyboard and per-mouse input overrides"),
        ("modules", "Modules", "view-list-symbolic", "Install, enable and configure HyprDesk modules"),
        ("switcher", "App Switcher", "preferences-system-windows", "Alt+Tab switcher activation, behavior and shortcuts"),
        ("audio-network", "Audio & Network", "audio-volume-high-symbolic", "Manage audio output, Wi-Fi and Bluetooth"),
        ("power", "Power & Session", "system-shutdown-symbolic", "Battery, power profiles, idle service and session actions"),
        ("keybinds", "Keybinds", "preferences-desktop-keyboard-shortcuts", "Visual Hyprland shortcut editor"),
        ("windows", "Windows & Workspaces", "view-fullscreen-symbolic", "Manage windows, workspaces and layouts"),
        ("rules", "Window Rules", "applications-system-symbolic", "Per-application window behavior and matching rules"),
        ("workspace-rules", "Workspace Rules", "view-grid-symbolic", "Per-workspace monitor, layout and decoration rules"),
        ("startup", "Startup Applications", "application-x-executable-symbolic", "Manage applications launched at login"),
        ("services", "User Services", "preferences-system-services-symbolic", "Manage systemd services in your user session"),
        ("utilities", "Desktop Tools", "applications-utilities-symbolic", "Clipboard and screenshot utilities"),
        ("theme-studio", "Theme Studio", "preferences-desktop-theme", "Install, edit, preview and apply system theme palettes"),
        ("appearance", "Appearance & Effects", "preferences-desktop-theme", "Noctalia palette, Hyprland layout and visual effects"),
        ("preferences", "Preferences", "emblem-system-symbolic", "Application behavior and preferences"),
        ("diagnostics", "Diagnostics", "utilities-system-monitor-symbolic", "Hyprland health, configuration errors and system report"),
        ("system-monitor", "Activity Center", "utilities-system-monitor-symbolic", "Live performance, application and hardware intelligence"),
    ]

    class SettingsWindow(Gtk.Window):
        def __init__(self):
            super().__init__(title="HyprDesk")
            self.set_name("hyprdesk-settings")
            self.set_decorated(False)
            self.set_resizable(True)
            self.set_position(Gtk.WindowPosition.CENTER)
            screen = Gdk.Screen.get_default()
            if screen is not None:
                monitor = screen.get_primary_monitor()
                geometry = screen.get_monitor_geometry(monitor)
                # Match the requested proportions of the physical monitor,
                # not the panel-reduced workarea.
                width = max(1, int(geometry.height * 0.70))
                height = max(1, round(width * 1.10))
            else:
                width, height = 1120, 740
            self.set_default_size(width, height)
            # Do not let a hard GTK minimum override the requested monitor ratio.
            self.connect("destroy", Gtk.main_quit)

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
            sidebar.set_size_request(270, -1)
            sidebar.set_border_width(16)
            sidebar.get_style_context().add_class("hd-sidebar")
            root_box.pack_start(sidebar, False, False, 0)

            # macOS-style traffic lights for the undecorated window.
            window_controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            window_controls.get_style_context().add_class("hd-window-controls")
            close_control = Gtk.Button()
            close_control.set_tooltip_text("Close")
            close_control.get_style_context().add_class("hd-close")
            close_control.connect("clicked", lambda *_: self.destroy())
            minimize_control = Gtk.Button()
            minimize_control.set_tooltip_text("Minimize")
            minimize_control.get_style_context().add_class("hd-minimize")
            minimize_control.connect("clicked", lambda *_: self.iconify())
            zoom_control = Gtk.Button()
            zoom_control.set_tooltip_text("Zoom")
            zoom_control.get_style_context().add_class("hd-zoom")
            zoom_control.connect("clicked", lambda *_: self.unmaximize() if self.is_maximized() else self.maximize())
            for control in (close_control, minimize_control, zoom_control):
                control.set_relief(Gtk.ReliefStyle.NONE)
                control.set_focus_on_click(False)
                control.set_size_request(13, 13)
                window_controls.pack_start(control, False, False, 0)
            sidebar.pack_start(window_controls, False, False, 2)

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
            nav_scroll = Gtk.ScrolledWindow()
            nav_scroll.set_name("hd-navigation-scroll")
            nav_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            nav_scroll.set_shadow_type(Gtk.ShadowType.NONE)
            nav_scroll.set_hexpand(True)
            nav_scroll.set_vexpand(True)
            nav_scroll.add(self.nav)
            sidebar.pack_start(nav_scroll, True, True, 0)
            self.nav_rows = {}
            self.nav_search = {}
            page_keywords = {
                "overview": "home dashboard quick access",
                "hyprland": "lua configuration config editor backup restore reload errors",
                "displays": "monitor display resolution refresh rate scale rotation transform position vrr hdr color profile",
                "input": "keyboard mouse pointer touchpad sensitivity acceleration repeat scroll gestures swipe",
                "device-profiles": "per device profiles keyboard mouse sensitivity acceleration natural scroll enabled keybinds left handed",
                "modules": "plugins tools install enable disable configure",
                "switcher": "alt tab app switcher window switcher thumbnails timeout maximize restore shortcut enable disable",
                "audio-network": "audio volume sound mute output pipewire wpctl network wifi ethernet nmcli bluetooth bluez",
                "power": "battery power saver balanced performance powerprofilesctl suspend lock screen session idle hypridle systemd",
                "keybinds": "keyboard shortcuts hotkeys bindings visual editor",
                "windows": "window workspace monitor display layout focus float maximize minimize restore snap",
                "rules": "window rules application class title regex floating workspace monitor opacity blur shadow rounding",
                "workspace-rules": "workspace rules monitor assignment persistent gaps border shadow rounding layout animation default name",
                "startup": "startup autostart login launch application command enable disable",
                "services": "systemd user service start stop restart enable disable journal logs",
                "utilities": "clipboard screenshot capture",
                "theme-studio": "themes macos theme manager palette colors visual editor json code gtk gtk3 gtk4 install apply backup restore",
                "appearance": "theme palette color gaps spacing border opacity rounding blur animations effects",
                "preferences": "application behavior compact confirm",
                "diagnostics": "system report health status errors",
                "system-monitor": "system monitor cpu memory ram swap disk gpu processes task manager terminate end process",
            }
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
                self.nav_search[page_id] = f"{label} {_description} {page_keywords.get(page_id, '')}".casefold()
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
            content.pack_start(header, False, False, 0)
            self.page_description = Gtk.Label()
            self.page_description.set_xalign(0)
            self.page_description.get_style_context().add_class("hd-muted")
            self.page_description.set_margin_bottom(20)
            content.pack_start(self.page_description, False, False, 0)

            self.stack = Gtk.Stack()
            self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
            self.stack.set_transition_duration(140)
            self.stack.set_hexpand(True)
            self.stack.set_vexpand(True)

            self.page_scroll = Gtk.ScrolledWindow()
            self.page_scroll.set_name("hd-page-scroll")
            self.page_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            self.page_scroll.set_shadow_type(Gtk.ShadowType.NONE)
            self.page_scroll.set_hexpand(True)
            self.page_scroll.set_vexpand(True)
            self.page_scroll.add(self.stack)
            content.pack_start(self.page_scroll, True, True, 0)

            # Build only the initial page. Other pages are constructed on first use.
            self.build_overview()
            self._built_pages = {"overview"}
            self._page_builders = {
                "hyprland": lambda: self.build_hyprland_config(),
                "displays": lambda: self.build_tool_page("displays", "Display Settings", "Configure connected displays with a reversible preview.", "displays", "Manage Displays", "Resolution, refresh rate, scale, position, rotation, VRR, bit depth and color management."),
                "input": lambda: self.build_tool_page("input", "Input Devices", "Configure keyboard repeat, pointer behavior and touchpad settings without changing your keyboard layouts.", "input", "Open Input Settings", "Your XKB layout and layout-switching options are preserved."),
                "device-profiles": lambda: self.build_tool_page("device-profiles", "Device Profiles", "Configure separate settings for individual connected keyboards and pointing devices.", "device-profiles", "Manage Device Profiles", "Per-device sensitivity, acceleration, natural scrolling, enabled state and keybind handling."),
                "modules": lambda: self.build_modules(),
                "switcher": lambda: self.build_switcher(),
                "power": lambda: self.build_tool_page("power", "Power & Session", "Manage power profiles, the user idle service, screen lock and suspend actions.", "power", "Manage Power & Session", "Battery state and available power controls are detected at runtime."),
                "audio-network": lambda: self.build_tool_page("audio-network", "Audio & Network", "Control the default audio output, Wi-Fi radio and Bluetooth adapter from this window.", "audio-network", "Manage Audio & Network", "Uses installed PipeWire, NetworkManager and BlueZ command-line interfaces."),
                "keybinds": lambda: self.build_tool_page("keybinds", "Visual Keybind Manager", "Inspect, add, edit and safely override Hyprland shortcuts.", "keybinds", "Open Keybind Manager", "The editor shows live Hyprland bindings and keeps managed changes reversible."),
                "windows": lambda: self.build_tool_page("windows", "Window & Workspace Manager", "Control windows, workspaces and runtime layouts from one place.", "windows", "Open Window Manager", "Includes focus, move, float, maximize, pin, minimize/restore and workspace tools."),
                "rules": lambda: self.build_tool_page("rules", "Window Rules", "Create per-application window behavior without editing Lua by hand.", "rules", "Manage Window Rules", "Match windows by class, title or tag and apply layout, opacity, workspace and visual effects."),
                "workspace-rules": lambda: self.build_tool_page("workspace-rules", "Workspace Rules", "Assign workspaces to monitors and customize per-workspace behavior.", "workspace-rules", "Manage Workspace Rules", "Set monitor, default/persistent behavior, layout, gaps, borders, shadows and rounding."),
                "startup": lambda: self.build_tool_page("startup", "Startup Applications", "Choose which applications start with your user session.", "startup", "Manage Startup Apps", "Manage user and system autostart entries without editing system files."),
                "services": lambda: self.build_tool_page("services", "User Services", "Inspect and control systemd services belonging to your user session.", "services", "Manage User Services", "Start, stop, restart, enable, disable and inspect logs without touching system services."),
                "utilities": lambda: self.build_tool_page("utilities", "Desktop Utilities", "Useful Wayland tools without a resident background service.", "utilities", "Open Desktop Tools", "Clipboard operations and full-screen or region screenshots are available on demand."),
                "theme-studio": lambda: self.build_tool_page("theme-studio", "Theme Studio", "Manage system theme packages and edit their palettes visually or as code.", "theme-studio", "Open Theme Studio", "macOS palette editor, safe user copies, backups and GTK 3/4 application."),
                "appearance": lambda: self.build_appearance(),
                "preferences": lambda: self.build_preferences(),
                "system-monitor": lambda: self.build_tool_page("system-monitor", "Activity Center", "Explore live performance, applications and hardware telemetry.", "system-monitor", "Open Activity Center", "CPU, memory, GPU, disk, network, sensors, application icons and process inspection."),
                "diagnostics": lambda: self.build_tool_page("diagnostics", "System Diagnostics", "Inspect Hyprland status, configuration errors, displays and workspaces.", "diagnostics", "Refresh diagnostics", "On-demand read-only system report with copy-to-clipboard support."),
            }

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
                ("App Switcher", "Alt+Tab behavior and activation", "switcher", "preferences-system-windows"),
                ("Audio & Network", "Volume, Wi-Fi and Bluetooth", "audio-network", "audio-volume-high-symbolic"),
                ("Power & Session", "Battery, idle and suspend", "power", "system-shutdown-symbolic"),
                ("Input & Gestures", "Keyboard, mouse and touchpad", "input", "input-mouse-symbolic"),
                ("Device Profiles", "Per-device input settings", "device-profiles", "input-keyboard-symbolic"),
                ("Theme Studio", "Edit and apply system themes", "theme-studio", "preferences-desktop-theme"),
                ("Appearance & Effects", "Gaps, borders, blur and animations", "appearance", "preferences-desktop-theme"),
                ("Hyprland Configuration", "Edit and safely apply Lua settings", "hyprland", "preferences-system-symbolic"),
                ("Display Settings", "Resolution, scale and rotation", "displays", "video-display-symbolic"),
                ("Window Rules", "Per-application behavior", "rules", "applications-system-symbolic"),
                ("Workspace Rules", "Assign monitors and layouts", "workspace-rules", "view-grid-symbolic"),
                ("Startup Applications", "Manage apps launched at login", "startup", "application-x-executable-symbolic"),
                ("System Monitor", "Resources and running processes", "system-monitor", "utilities-system-monitor-symbolic"),
                ("User Services", "Control systemd user services", "services", "preferences-system-services-symbolic"),
            ]
            for index, (title, detail, target, icon) in enumerate(quick):
                button = Gtk.Button()
                button.set_relief(Gtk.ReliefStyle.NONE)
                button.add(self.card(title, detail, icon))
                button.connect("clicked", lambda _b, name=target: self.select_page(name))
                grid.attach(button, index % 2, index // 2, 1, 1)
            page.pack_start(grid, False, False, 0)
            self.stack.add_named(page, "overview")
            GLib.idle_add(self.update_overview)

        def build_hyprland_config(self):
            page = self.page_box()
            from embedded_pages import create_hyprland_config_page
            embedded = create_hyprland_config_page(Gtk, Gdk, GLib)
            page.pack_start(embedded, True, True, 0)
            self.stack.add_named(page, "hyprland")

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

        def build_switcher(self):
            page = self.page_box()
            page.pack_start(self.card(
                "Alt+Tab Window Switcher",
                "Manage the HyprDesk integration with Noctalia's native thumbnail switcher. The switcher remains native; HyprDesk controls activation and the maximize/restore behavior.",
                "preferences-system-windows",
            ), False, False, 0)
            try:
                status = manager.status().get("window-zoom")
                schema = manager.module_schema("window-zoom")
                values = manager.load_module_settings("window-zoom")
            except ModuleError as error:
                page.pack_start(self.card("Switcher module unavailable", str(error)), False, False, 0)
                self.stack.add_named(page, "switcher")
                return

            enabled_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            enabled_text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            enabled_title = Gtk.Label(label="Enable Alt+Tab integration")
            enabled_title.set_xalign(0)
            enabled_title.get_style_context().add_class("hd-section")
            enabled_hint = Gtk.Label(label="Installs or removes only the managed Hyprland Lua import; your Noctalia switcher remains untouched.")
            enabled_hint.set_xalign(0)
            enabled_hint.set_line_wrap(True)
            enabled_hint.get_style_context().add_class("hd-muted")
            enabled_text.pack_start(enabled_title, False, False, 0)
            enabled_text.pack_start(enabled_hint, False, False, 0)
            enabled_row.pack_start(enabled_text, True, True, 0)
            self.switcher_toggle = Gtk.Switch()
            self.switcher_toggle.set_active(bool(status and status["enabled"]))
            self.switcher_toggle.connect("notify::active", self.toggle_module, "window-zoom")
            enabled_row.pack_end(self.switcher_toggle, False, False, 0)
            page.pack_start(enabled_row, False, False, 8)

            section = Gtk.Label(label="Behavior")
            section.set_xalign(0)
            section.get_style_context().add_class("hd-section")
            page.pack_start(section, False, False, 4)
            form = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            controls = {}
            for item in schema:
                key = item["key"]
                label = Gtk.Label(label=item.get("label", key.replace("_", " ").title()))
                label.set_xalign(0)
                form.pack_start(label, False, False, 0)
                kind = item["type"]
                if kind == "boolean":
                    control = Gtk.CheckButton()
                    control.set_active(bool(values[key]))
                elif kind == "integer":
                    lower, upper = int(item.get("min", 0)), int(item.get("max", 100))
                    step = int(item.get("step", 1))
                    adjustment = Gtk.Adjustment(
                        value=int(values[key]), lower=lower, upper=upper,
                        step_increment=step, page_increment=step * 10,
                    )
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
                form.pack_start(control, False, False, 0)
                if item.get("description"):
                    hint = Gtk.Label(label=item["description"])
                    hint.set_xalign(0)
                    hint.set_line_wrap(True)
                    hint.get_style_context().add_class("hd-muted")
                    form.pack_start(hint, False, False, 0)
            page.pack_start(form, False, False, 0)

            note = self.card(
                "Thumbnail appearance",
                "Thumbnail size, grid layout, card styling and the native switcher's own selection behavior are controlled by Noctalia. HyprDesk deliberately does not duplicate or override those shell settings.",
                "view-grid-symbolic",
            )
            page.pack_start(note, False, False, 0)
            actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            save = Gtk.Button(label="Save switcher settings")
            save.get_style_context().add_class("suggested-action")
            def save_switcher(_button):
                try:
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
                        elif item["type"] == "string":
                            updated[key] = control.get_text()
                    manager.update_module_settings("window-zoom", updated)
                    self.show_info("Switcher settings saved", "The managed Alt+Tab integration has been updated.")
                except (ModuleError, ValueError) as error:
                    self.show_error("Could not save switcher settings", error)
            save.connect("clicked", save_switcher)
            actions.pack_end(save, False, False, 0)
            page.pack_start(actions, False, False, 0)
            self.stack.add_named(page, "switcher")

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
            elif command == "diagnostics":
                from embedded_pages import create_diagnostics_page
                embedded = create_diagnostics_page(Gtk, Gdk, GLib)
            elif command == "input":
                from embedded_pages import create_hyprland_input_page
                embedded = create_hyprland_input_page(Gtk, Gdk, GLib)
            elif command == "device-profiles":
                from embedded_pages import create_device_settings_page
                embedded = create_device_settings_page(Gtk, Gdk, GLib)
            elif command == "displays":
                from embedded_pages import create_display_settings_page
                embedded = create_display_settings_page(Gtk, Gdk, GLib)
            elif command == "system-monitor":
                from embedded_pages import create_system_monitor_page
                embedded = create_system_monitor_page(Gtk, Gdk, GLib)
            elif command == "audio-network":
                from embedded_pages import create_audio_network_page
                embedded = create_audio_network_page(Gtk, Gdk, GLib)
            elif command == "power":
                from embedded_pages import create_power_page
                embedded = create_power_page(Gtk, Gdk, GLib)
            elif command == "rules":
                from embedded_pages import create_window_rules_page
                embedded = create_window_rules_page(Gtk, Gdk, GLib)
            elif command == "workspace-rules":
                from embedded_pages import create_workspace_rules_page
                embedded = create_workspace_rules_page(Gtk, Gdk, GLib)
            elif command == "startup":
                from embedded_pages import create_startup_apps_page
                embedded = create_startup_apps_page(Gtk, Gdk, GLib)
            elif command == "services":
                from embedded_pages import create_user_services_page
                embedded = create_user_services_page(Gtk, Gdk, GLib)
            elif command == "theme-studio":
                from embedded_pages import create_theme_studio_page
                embedded = create_theme_studio_page(Gtk, Gdk, GLib)
            else:
                raise RuntimeError(f"Unknown embedded HyprDesk page: {command}")
            page.pack_start(embedded, True, True, 0)
            self.stack.add_named(page, page_id)
            if page_id in ("keybinds", "windows", "rules", "workspace-rules", "services", "displays", "audio-network", "power", "theme-studio"):
                GLib.idle_add(embedded.refresh)
            elif page_id == "utilities":
                GLib.idle_add(embedded.read_clipboard)
            elif page_id == "diagnostics":
                GLib.idle_add(embedded.refresh)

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
            from embedded_pages import create_hyprland_controls_page
            controls = create_hyprland_controls_page(Gtk, Gdk, GLib)
            page.pack_start(controls, True, True, 0)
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

        def _ensure_page(self, page_id):
            if page_id in self._built_pages:
                page = self.stack.get_child_by_name(page_id)
                if page is not None:
                    page.show_all()
                return
            builder = self._page_builders.get(page_id)
            if builder is None:
                return
            try:
                builder()
                page = self.stack.get_child_by_name(page_id)
                if page is None:
                    raise RuntimeError(f"Page builder did not register '{page_id}' in the navigation stack.")
                # Lazy pages are inserted after the main window has already
                # been shown. GTK does not automatically show newly-added
                # descendants, so explicitly reveal the complete page tree.
                page.show_all()
                self._built_pages.add(page_id)
            except Exception as error:
                import traceback
                from pathlib import Path
                log_path = Path.home() / ".cache" / "hyprdesk" / "settings.log"
                try:
                    log_path.parent.mkdir(parents=True, exist_ok=True)
                    with log_path.open("a", encoding="utf-8") as log:
                        log.write(f"\\n[{page_id}] Page construction failed: {error}\\n")
                        traceback.print_exc(file=log)
                except OSError:
                    pass
                failed = self.page_box()
                failed.pack_start(self.card(
                    "This section could not be opened",
                    f"{page_id}: {error}\\nDetails saved to {log_path}",
                    "dialog-error-symbolic",
                ), False, False, 0)
                retry = Gtk.Button(label="Retry")
                retry.set_halign(Gtk.Align.START)
                retry.connect("clicked", lambda *_: self.retry_page(page_id))
                failed.pack_start(retry, False, False, 0)
                previous = self.stack.get_child_by_name(page_id)
                if previous is not None:
                    self.stack.remove(previous)
                self.stack.add_named(failed, page_id)
                failed.show_all()
                self._built_pages.add(page_id)

        def retry_page(self, page_id):
            page = self.stack.get_child_by_name(page_id)
            if page is not None:
                self.stack.remove(page)
            self._built_pages.discard(page_id)
            self._ensure_page(page_id)
            self.stack.set_visible_child_name(page_id)

        def on_navigation(self, _list, row):
            if row is None:
                return
            page_id = row.get_name()
            self._ensure_page(page_id)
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
            try:
                schema = manager.module_schema(module_id)
            except ModuleError as error:
                self.show_error("Could not read module settings", error)
                return

            editor_page = self.page_box()
            controls = {}
            raw_editor = None
            config_path = None

            if schema:
                try:
                    values = manager.load_module_settings(module_id)
                except ModuleError as error:
                    self.show_error("Could not read module settings", error)
                    return
                editor_page.pack_start(self.card(
                    f"{module_id} settings",
                    "Configure this module without leaving the main HyprDesk window.",
                    "emblem-system-symbolic",
                ), False, False, 0)
                form = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
                for item in schema:
                    key = item["key"]
                    label = Gtk.Label(label=item.get("label", key.replace("_", " ").title()))
                    label.set_xalign(0)
                    form.pack_start(label, False, False, 0)
                    kind = item["type"]
                    if kind == "boolean":
                        control = Gtk.CheckButton()
                        control.set_active(bool(values[key]))
                    elif kind == "integer":
                        lower, upper = int(item.get("min", 0)), int(item.get("max", 100))
                        step = int(item.get("step", 1))
                        adjustment = Gtk.Adjustment(
                            value=int(values[key]), lower=lower, upper=upper,
                            step_increment=step, page_increment=step * 10,
                        )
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
                    form.pack_start(control, False, False, 0)
                    if item.get("description"):
                        hint = Gtk.Label(label=item["description"])
                        hint.set_xalign(0)
                        hint.set_line_wrap(True)
                        hint.get_style_context().add_class("hd-muted")
                        form.pack_start(hint, False, False, 0)
                form_scroll = Gtk.ScrolledWindow()
                form_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
                form_scroll.add(form)
                editor_page.pack_start(form_scroll, True, True, 0)
            else:
                try:
                    config_path = manager.configure(module_id)
                    config_text = config_path.read_text(encoding="utf-8")
                except (ModuleError, OSError) as error:
                    self.show_error("Could not read module settings", error)
                    return
                editor_page.pack_start(self.card(
                    f"{module_id} configuration",
                    "Edit this module's TOML configuration directly inside HyprDesk. The file is validated before saving.",
                    "text-x-generic-symbolic",
                ), False, False, 0)
                raw_editor = Gtk.TextView()
                raw_editor.set_monospace(True)
                raw_editor.set_wrap_mode(Gtk.WrapMode.NONE)
                raw_editor.get_buffer().set_text(config_text)
                editor_scroll = Gtk.ScrolledWindow()
                editor_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
                editor_scroll.add(raw_editor)
                editor_page.pack_start(editor_scroll, True, True, 0)

            actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            back = Gtk.Button(label="Back to modules")
            back.connect("clicked", lambda *_: self.select_page("modules"))
            save = Gtk.Button(label="Save settings")
            save.get_style_context().add_class("suggested-action")

            def save_config(_button):
                try:
                    if schema:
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
                            elif item["type"] == "string":
                                updated[key] = control.get_text()
                        manager.update_module_settings(module_id, updated)
                    else:
                        start, finish = raw_editor.get_buffer().get_bounds()
                        content = raw_editor.get_buffer().get_text(start, finish, True)
                        tomllib.loads(content)
                        config_path.write_text(content, encoding="utf-8")
                    self.show_info("Settings saved", f"{module_id} settings were saved.")
                    self.populate_modules()
                except (ModuleError, OSError, tomllib.TOMLDecodeError, ValueError) as error:
                    self.show_error("Could not save module settings", error)

            save.connect("clicked", save_config)
            actions.pack_start(back, False, False, 0)
            actions.pack_end(save, False, False, 0)
            editor_page.pack_start(actions, False, False, 0)

            existing = self.stack.get_child_by_name("module-config")
            if existing is not None:
                self.stack.remove(existing)
            self.stack.add_named(editor_page, "module-config")
            self.stack.set_visible_child_name("module-config")
            self.page_title.set_text(f"{module_id} Settings")
            self.page_description.set_text("Module settings editor")
            editor_page.show_all()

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
    window.show_all()
    splash.destroy()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]).resolve()))
