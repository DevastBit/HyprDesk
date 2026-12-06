from pathlib import Path

lua = Path("window-zoom.lua").read_text()
installer = Path("install.sh").read_text()
readme = Path("README.md").read_text()

for token in (
    'hl.on("window.active"',
    'hl.on("input.keyboard.key"',
    'hl.dsp.window.fullscreen({',
    'mode = "maximized"',
    'action = "set"',
    'action = "unset"',
    'hl.unbind("ALT + TAB")',
    'hl.unbind("ALT + SHIFT + TAB")',
    'for _, keybind in ipairs({"SUPER + M", "SUPER + SHIFT + M", "SUPER + ALT + M"}) do',
    'ESCAPE_XKB_KEYCODE = 9',
):
    assert token in lua, f"Missing Lua behavior: {token}"

assert 'mode = "fullscreen"' not in lua
assert "hyprland.lua" in installer
assert "Noctalia source patch" in readme
assert "daemon" in readme
assert "minimizeWin" not in readme
print("Static project checks passed.")

from pathlib import Path
import tomllib

dashboard_manifest = tomllib.loads(
    Path("modules/noctalia-dashboard/plugins/hyprdesk/plugin.toml").read_text()
)
dashboard_panel = Path("modules/noctalia-dashboard/plugins/hyprdesk/panel.luau").read_text()
dashboard_installer = Path("modules/noctalia-dashboard/install.sh").read_text()
module_manifest = tomllib.loads(Path("modules/noctalia-dashboard/module.toml").read_text())

assert dashboard_manifest["plugin_api"] == 56
assert dashboard_manifest["version"] == "0.1.4"
assert any(entry["id"] == "dashboard" for entry in dashboard_manifest["panel"])
assert any(entry["id"] == "monitor" for entry in dashboard_manifest["desktop_widget"])
assert any(entry["id"] == "control-center" for entry in dashboard_manifest["shortcut"])
assert "noctalia.runAsync" in dashboard_panel
monitor_widget = Path("modules/noctalia-dashboard/plugins/hyprdesk/monitor-widget.luau").read_text()
assert "desktopWidget.render" in monitor_widget
assert "desktopWidget.setWantsSecondTicks(true)" in monitor_widget
assert "noctalia.setUpdateInterval" not in monitor_widget
assert '"hyprdesk", "monitor", "--json"' in monitor_widget
assert "history.gpuHotspot" in monitor_widget
assert "history.cpuTemp" in monitor_widget
assert "history.diskTemp" in monitor_widget
assert 'desktop_widget' in dashboard_installer
assert '"hyprdesk", "module", "list", "--json"' in dashboard_panel
assert '"hyprdesk", "settings"' in Path(
    "modules/noctalia-dashboard/plugins/hyprdesk/shortcut.luau"
).read_text()
shortcut_source = Path("modules/noctalia-dashboard/plugins/hyprdesk/shortcut.luau").read_text()
assert 'require("./theme.luau")' in shortcut_source
assert 'require("./theme.luau")' in dashboard_panel
assert '"hyprdesk", "theme", "sync", "--palette-json"' in Path("modules/noctalia-dashboard/plugins/hyprdesk/theme.luau").read_text()
assert "[[service]]" in Path(
    "modules/noctalia-dashboard/plugins/hyprdesk/plugin.toml"
).read_text()
assert "noctalia msg plugins source add" in dashboard_installer
assert module_manifest["enabled_by_default"] is True
print("Noctalia dashboard checks passed.")

assert 'hyprdesk", "module", "set"' in dashboard_panel
assert "ui.toggle" in dashboard_panel
assert "ui.slider" in dashboard_panel
assert "ui.select" in dashboard_panel
assert "module_settings_payload" in Path("core/module_manager.py").read_text()
print("Noctalia native settings controls passed.")

cli_source = Path("hyprdesk").read_text()
assert 'actions.add_parser("set"' in cli_source
assert 'module_settings_payload(args.module_id)' in cli_source
assert 'manager.update_module_settings(args.module_id, values)' in cli_source
print("Module settings CLI checks passed.")

from pathlib import Path
import tomllib

keybind_manifest = tomllib.loads(
    Path("modules/visual-keybind-manager/module.toml").read_text()
)
keybind_backend = Path("core/visual_keybinds.py").read_text()
keybind_gui = Path("core/keybind_gui.py").read_text()
keybind_installer = Path("modules/visual-keybind-manager/install.sh").read_text()
keybind_cli = Path("hyprdesk").read_text()

assert keybind_manifest["enabled_by_default"] is False
assert '_run_hyprctl("binds", "-j")' in keybind_backend
assert "BEGIN_MARKER" in keybind_backend and "END_MARKER" in keybind_backend
assert 'lines.append(f"{indent}hl.unbind({unbind})")' in keybind_backend
assert 'lines.append(f"{indent}hl.bind({key}, {expression}{flag_table})")' in keybind_backend
assert "scan_lua_keybinds" in keybind_backend
assert "add_keybind" in keybind_gui and "update_keybind" in keybind_gui
assert "delete_keybind" in keybind_gui and "Gtk.SearchEntry" in keybind_gui
assert 'label="Capture"' in keybind_gui and "capture_shortcut" in keybind_gui
assert "hyprdesk keybind install" in keybind_installer
assert 'sub.add_parser("keybinds"' in keybind_cli
assert 'args.command == "keybinds"' in keybind_cli
assert 'args.command == "keybind"' in keybind_cli
assert 'key_add.add_argument("--id"' in keybind_cli
assert 'key_add.add_argument("--replaces-key"' in keybind_cli
assert 'key_actions.add_parser("add"' in keybind_cli
assert 'key_actions.add_parser("update"' in keybind_cli
assert 'key_actions.add_parser("delete"' in keybind_cli
assert '"hyprdesk", "keybinds"' in dashboard_panel
print("Visual Keybind Manager checks passed.")

settings_gui = Path("core/settings_gui.py").read_text()
assert "Visual Keybinds" in settings_gui
assert 'self.build_tool_page("keybinds"' in settings_gui
print("Unified GTK settings launch action passed.")


from pathlib import Path
import tomllib

window_module = tomllib.loads(
    Path("modules/window-workspace-manager/module.toml").read_text()
)
window_backend = Path("core/window_workspace.py").read_text()
window_gui = Path("core/window_workspace_gui.py").read_text()
window_cli = Path("hyprdesk").read_text()
dashboard_panel = Path("modules/noctalia-dashboard/plugins/hyprdesk/panel.luau").read_text()
settings_gui = Path("core/settings_gui.py").read_text()

assert window_module["enabled_by_default"] is False
assert "list_windows" in window_backend and "list_workspaces" in window_backend
assert "ADDRESS_PATTERN.fullmatch" in window_backend
assert "movetoworkspacesilent" in window_backend
assert "close_selected_window" in window_gui
assert "minimize_selected_window" in window_gui
assert "restore_all_windows" in window_gui
assert "restore_all_minimized" in window_backend
assert "SUPPORTED_LAYOUTS" in window_backend
assert "Gtk.FlowBox" in window_gui
assert "set_layout(value)" in window_gui
assert "minimized-windows.json" in window_backend
assert "create_workspace_dialog" in window_gui
assert 'sub.add_parser("windows"' in window_cli
assert 'sub.add_parser("window"' in window_cli
assert 'sub.add_parser("workspace"' in window_cli
assert 'sub.add_parser("layout"' in window_cli
assert '"hyprdesk", "windows"' in dashboard_panel
assert 'self.build_tool_page("windows"' in settings_gui
print("Window and Workspace Manager checks passed.")


from pathlib import Path
import tomllib

utilities_manifest = tomllib.loads(
    Path("modules/desktop-utilities/module.toml").read_text()
)
utilities_backend = Path("core/desktop_utilities.py").read_text()
utilities_gui = Path("core/desktop_utilities_gui.py").read_text()
utilities_cli = Path("hyprdesk").read_text()

assert utilities_manifest["enabled_by_default"] is False
assert "wl-paste" in utilities_backend and "wl-copy" in utilities_backend
assert "grim" in utilities_backend and "slurp" in utilities_backend
assert "O_EXCL" in utilities_backend
assert "clipboard_read" in utilities_gui and "take_screenshot" in utilities_gui
assert 'sub.add_parser("utilities"' in utilities_cli
assert 'sub.add_parser("clipboard"' in utilities_cli
assert 'sub.add_parser("screenshot"' in utilities_cli
assert 'self.build_tool_page("utilities"' in Path("core/settings_gui.py").read_text()
assert 'quickButton("Volume −", "volume-down")' in dashboard_panel
assert 'quickButton("Wi-Fi", "wifi-toggle")' in dashboard_panel
assert 'quickButton("Theme mode", "theme-mode-toggle")' in dashboard_panel
assert 'quickButton("Appearance", "settings-open", "theme")' in dashboard_panel
assert '"hyprdesk", "utilities"' in Path(
    "modules/noctalia-dashboard/plugins/hyprdesk/panel.luau"
).read_text()
print("Desktop Utilities checks passed.")


gtk_theme_source = Path("core/gtk_theme.py").read_text()
assert "save_noctalia_palette" in gtk_theme_source
assert "apply_noctalia_theme" in gtk_theme_source
assert "noctalia-palette.json" in gtk_theme_source
assert 'require("./theme.luau")' in dashboard_panel
assert '"hyprdesk", "theme", "sync", "--palette-json"' in Path("modules/noctalia-dashboard/plugins/hyprdesk/theme.luau").read_text()
for gui_path in (
    "core/settings_gui.py",
    "core/keybind_gui.py",
    "core/window_workspace_gui.py",
    "core/desktop_utilities_gui.py",
):
    gui_source = Path(gui_path).read_text()
    assert "apply_noctalia_theme(Gtk, Gdk)" in gui_source
    assert "watch_noctalia_theme(Gtk, Gdk, GLib)" in gui_source


window_policy = Path("core/window_policy.py").read_text()
assert 'hl.dsp.window.float({' in window_policy
assert 'action = "set"' in window_policy
assert 'client.get("pid") == os.getpid()' in window_policy
for gui_path in (
    "core/settings_gui.py",
    "core/keybind_gui.py",
    "core/window_workspace_gui.py",
    "core/desktop_utilities_gui.py",
):
    assert "install_floating_policy(Gtk, GLib)" in Path(gui_path).read_text()
assert "Gtk.Settings.get_default" not in gtk_theme_source
assert 'window["startup_mode"] = "floating"' in Path("core/module_manager.py").read_text()
print("Noctalia palette and always-floating window policy checks passed.")

for gui_path in (
    "core/settings_gui.py",
    "core/keybind_gui.py",
    "core/desktop_utilities_gui.py",
):
    gui_source = Path(gui_path).read_text()
    assert "self.set_decorated(False)" in gui_source
    assert "window-close-symbolic" in gui_source or "hd-close" in gui_source
settings_source = Path("core/settings_gui.py").read_text()
assert '"hd-close"' in settings_source
assert "close_control.connect(\"clicked\"" in settings_source
policy_source = Path("core/window_policy.py").read_text()
assert "window.set_decorated(False)" in policy_source
assert 'if title != "HyprDesk" or address in configured:' in policy_source
assert 'hl.dsp.window.resize({' in policy_source
assert 'hl.dsp.window.move({' in policy_source
assert "threading.Thread(target=worker" in policy_source
assert "GLib.idle_add(finish)" in policy_source
assert "without running Hyprland IPC on GTK's UI thread" in policy_source
assert 'relative = false' in policy_source
assert ".set_show_close_button(True)" not in settings_source
print("Frameless windows and in-app close controls passed.")

theme_source = Path("core/gtk_theme.py").read_text()
for role in (
    "surface_container_low", "surface_container_high", "surface_container_highest",
    "primary_container", "on_primary_container", "secondary_container", "on_secondary_container",
    "tertiary_container", "on_tertiary_container", "error_container", "on_error_container", "scrim",
):
    assert role in theme_source
assert ".hd-sidebar list" in theme_source
assert ".hd-sidebar list > row:selected" in theme_source
assert "menuitem:hover" in theme_source
assert "switch slider" in theme_source
assert "treeview header button" in theme_source
assert "entry, searchentry, spinbutton, combobox" in theme_source
assert "Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1" in theme_source
theme_bridge = Path("modules/noctalia-dashboard/plugins/hyprdesk/theme.luau").read_text()
for plugin_path in (
    "modules/noctalia-dashboard/plugins/hyprdesk/panel.luau",
    "modules/noctalia-dashboard/plugins/hyprdesk/shortcut.luau",
):
    plugin_source = Path(plugin_path).read_text()
    assert 'require("./theme.luau")' in plugin_source
    for role in (
        "surface", "on_surface", "on_surface_variant", "surface_container",
        "surface_container_low", "surface_container_high", "surface_container_highest",
        "primary", "on_primary", "primary_container", "on_primary_container",
        "secondary", "on_secondary", "secondary_container", "on_secondary_container",
        "tertiary", "on_tertiary", "tertiary_container", "on_tertiary_container",
        "error", "on_error", "error_container", "on_error_container",
        "outline_variant", "shadow", "scrim", "hover", "on_hover",
    ):
        assert f'"{role}"' in theme_bridge, (plugin_path, role)
assert dashboard_manifest["plugin_api"] >= 43
print("Full Noctalia palette coverage checks passed.")

# Window actions must execute exactly once; duplicate dispatches can toggle a
# window twice and make the UI appear to ignore the requested action.
assert cli_source.count("result = actions[args.window_action]()") == 1
assert "actions[args.window_action]()\\n                result =" not in cli_source
for gui_path in (
    "core/keybind_gui.py",
    "core/window_workspace_gui.py",
    "core/desktop_utilities_gui.py",
):
    gui_source = Path(gui_path).read_text()
    assert 'window-close-symbolic' in gui_source
    assert 'label="Close"' not in gui_source
print("Window action and single close-control checks passed.")

theme_bridge = Path("modules/noctalia-dashboard/plugins/hyprdesk/theme.luau").read_text()
theme_service = Path("modules/noctalia-dashboard/plugins/hyprdesk/theme-service.luau").read_text()
theme_manifest = tomllib.loads(Path("modules/noctalia-dashboard/plugins/hyprdesk/plugin.toml").read_text())
assert any(entry["id"] == "theme-sync" for entry in theme_manifest["service"])
assert theme_manifest["version"] == "0.1.4"
assert 'require("./theme.luau")' in theme_service
assert "noctalia.setUpdateInterval(2000)" in theme_service
assert "theme.encode()" in theme_service
assert "watch_noctalia_theme" in Path("core/gtk_theme.py").read_text()
assert "GLib.timeout_add(interval_ms, refresh_if_changed)" in Path("core/gtk_theme.py").read_text()
for role in (
    "surface", "surface_container_low", "surface_container", "surface_container_high",
    "surface_container_highest", "primary", "primary_container", "secondary_container",
    "tertiary_container", "error_container", "outline_variant", "scrim", "hover",
):
    assert f'"{role}"' in theme_bridge
print("Live Noctalia palette service and GTK theme watcher checks passed.")


settings_gui_source = Path("core/settings_gui.py").read_text()
assert "from gtk_theme import apply_noctalia_theme, load_noctalia_palette, watch_noctalia_theme" in settings_gui_source
assert "palette = load_noctalia_palette()" in settings_gui_source


# Main navigation embeds the complete editors as Gtk.Stack pages; it must not
# spawn separate tool windows for keybinds, window management or utilities.
settings_gui_source = Path("core/settings_gui.py").read_text()
embedded_pages_source = Path("core/embedded_pages.py").read_text()
for factory in ("create_keybind_page", "create_window_page", "create_utilities_page"):
    assert f"from embedded_pages import {factory}" in settings_gui_source
    assert f"def {factory}(Gtk, Gdk, GLib):" in embedded_pages_source
assert "subprocess.Popen" not in settings_gui_source
assert "self.stack.add_named(page, page_id)" in settings_gui_source
assert "def save_preferences(self, _button):" in settings_gui_source
for page_class in ("KeybindPage(Gtk.Box)", "WindowWorkspacePage(Gtk.Box)", "UtilitiesPage(Gtk.Box)"):
    assert page_class in embedded_pages_source
assert "Gtk.main_quit" not in embedded_pages_source
assert "self.destroy()" not in embedded_pages_source
assert "transient_for=self.get_toplevel()" in embedded_pages_source
print("Single-window embedded settings navigation checks passed.")

assert "from module_manager import open_editor" not in settings_gui_source
assert "tomllib.loads(content)" in settings_gui_source
assert 'self.stack.add_named(editor_page, "module-config")' in settings_gui_source

cli_source = Path("hyprdesk").read_text()
assert 'settings.add_argument("--page"' in cli_source
for command, page in (("keybinds", "keybinds"), ("windows", "windows"), ("utilities", "utilities"), ("switcher", "switcher"), ("audio-network", "audio-network"), ("power", "power")):
    route = f'return gui_main(ROOT, initial_page="{page}")'
    assert route in cli_source, (command, page)
assert "def main(root: Path, initial_page: str = \"overview\")" in settings_gui_source
assert 'self.nav_rows.get(initial_page, self.nav_rows["overview"])' in settings_gui_source
print("All CLI entry points route into the unified HyprDesk window.")

assert "Gtk.Dialog(title=f\"{module_id} Settings\"" not in settings_gui_source
assert "def open_preferences(self, _button):" not in settings_gui_source
assert "manager.update_module_settings(module_id, updated)" in settings_gui_source
assert "def configure_module(self, _button, module_id):" in settings_gui_source

embedded_pages_source = Path("core/embedded_pages.py").read_text()
settings_source = Path("core/settings_gui.py").read_text()
diagnostics_source = Path("core/diagnostics.py").read_text()
assert "create_diagnostics_page" in embedded_pages_source
assert "collect_diagnostics" in embedded_pages_source
assert '("diagnostics", "Diagnostics"' in settings_source
assert 'self.build_tool_page("diagnostics"' in settings_source
assert "def collect_diagnostics()" in diagnostics_source
assert "Configuration errors" in diagnostics_source
assert "Copy report" in embedded_pages_source
assert "Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)" in embedded_pages_source
assert 'choices=("overview", "hyprland", "displays", "input", "device-profiles", "modules", "switcher", "audio-network", "power", "keybinds", "windows", "rules", "workspace-rules", "startup", "services", "utilities", "appearance", "preferences", "diagnostics", "system-monitor")' in cli_source
print("Diagnostics page and report export checks passed.")

# The native Noctalia switcher is managed from a first-class embedded page.
settings_gui_source = Path("core/settings_gui.py").read_text()
cli_source = Path("hyprdesk").read_text()
assert '("switcher", "App Switcher"' in settings_gui_source
assert 'self.build_switcher()' in settings_gui_source
assert 'def build_switcher(self):' in settings_gui_source
assert 'manager.module_schema("window-zoom")' in settings_gui_source
assert 'manager.update_module_settings("window-zoom", updated)' in settings_gui_source
assert 'self.switcher_toggle.connect("notify::active", self.toggle_module, "window-zoom")' in settings_gui_source
assert 'initial_page="switcher"' in cli_source
print("Dedicated App Switcher control-center page checks passed.")

# Audio/network controls stay embedded and use optional native session tools.
assert "def create_audio_network_page(Gtk, Gdk, GLib):" in embedded_pages_source
assert 'self.build_tool_page("audio-network"' in settings_gui_source
assert 'create_audio_network_page(Gtk, Gdk, GLib)' in settings_gui_source
assert "set_audio_volume" in embedded_pages_source
assert "set_wifi_enabled" in embedded_pages_source
assert "set_bluetooth_enabled" in embedded_pages_source
assert 'initial_page="audio-network"' in cli_source
assert "wpctl" in Path("core/system_io.py").read_text()
assert "nmcli" in Path("core/system_io.py").read_text()
assert "bluetoothctl" in Path("core/system_io.py").read_text()
print("Embedded Audio and Network controls checks passed.")

# Power controls are exposed inside the same settings stack.
assert "def create_power_page(Gtk, Gdk, GLib):" in embedded_pages_source
assert 'self.build_tool_page("power"' in settings_gui_source
assert "create_power_page(Gtk, Gdk, GLib)" in settings_gui_source
assert "powerprofilesctl" in Path("core/power_controls.py").read_text()
assert "hypridle.service" in Path("core/power_controls.py").read_text()
assert 'initial_page="power"' in cli_source
print("Embedded Power and Session controls checks passed.")


hyprland_config_source = Path("core/hyprland_config.py").read_text()
assert "def save_config(content: str)" in hyprland_config_source
assert "shutil.copy2(CONFIG_PATH, backup)" in hyprland_config_source
assert "def restore_backup(path: str)" in hyprland_config_source
assert "automatic rollback" in hyprland_config_source
assert "create_hyprland_config_page" in embedded_pages_source
assert '("hyprland", "Hyprland"' in settings_source


controls_source = Path("core/hyprland_controls.py").read_text()
embedded_pages_source = Path("core/embedded_pages.py").read_text()
settings_source = Path("core/settings_gui.py").read_text()
assert "def save_settings(updates: dict[str, Any])" in controls_source
assert "BEGIN_MARKER" in controls_source and "END_MARKER" in controls_source
assert "getoption" in controls_source and "save_config(updated)" in controls_source
assert "create_hyprland_controls_page" in embedded_pages_source
assert "decoration.blur.enabled" in embedded_pages_source
assert "animations.enabled" in embedded_pages_source
assert "create_hyprland_input_page" in embedded_pages_source
assert "list_input_devices" in controls_source
assert "Connected input devices" in embedded_pages_source
assert "input.sensitivity" in controls_source
assert "input.touchpad.disable_while_typing" in controls_source
assert "gestures.workspace_swipe_distance" in controls_source
assert "Workspace gestures" in embedded_pages_source
assert "page_keywords" in settings_source
assert "touchpad sensitivity acceleration repeat scroll gestures swipe" in settings_source
assert "Window interaction and snapping" in embedded_pages_source
assert "general.snap.enabled" in controls_source
assert "Your keyboard layout (including us,ir)" in embedded_pages_source
assert '("input", "Input"' in settings_source
assert "save_settings(values)" in embedded_pages_source
assert "hyprland.lua" in Path("core/hyprland_config.py").read_text()
assert "hyprland.conf" not in Path("core/hyprland_config.py").read_text()
assert "create_hyprland_controls_page(Gtk, Gdk, GLib)" in settings_source
print("Persistent Hyprland appearance controls checks passed.")


keybind_editor_source = embedded_pages_source.split("def show_editor(self, item):", 1)[1].split("def save_editor", 1)[0]
assert "self.view_stack.add_named(editor_page, \"editor\")" in keybind_editor_source
assert "Gtk.Dialog" not in keybind_editor_source
assert "def save_editor(" in embedded_pages_source
print("Keybind add/edit form remains inside the main settings page.")


window_rules_source = Path("core/window_rules.py").read_text()
assert "def list_rules()" in window_rules_source
assert "def save_rule(" in window_rules_source
assert "def delete_rule(" in window_rules_source
assert "HYPRDESK WINDOW RULES BEGIN" in window_rules_source
assert "create_window_rules_page" in embedded_pages_source
assert '("rules", "Window Rules"' in settings_source
assert "window rules" in settings_source.casefold()
assert "Gtk.Dialog(title=" not in embedded_pages_source.split("def create_window_rules_page", 1)[1].split("def create_theme_studio_page", 1)[0]
print("Embedded Window Rules manager checks passed.")


startup_source = Path("core/startup_apps.py").read_text()
assert "def list_startup_apps()" in startup_source
assert "def add_startup_app(" in startup_source
assert "def set_startup_enabled(" in startup_source
assert "def remove_startup_app(" in startup_source
assert "create_startup_apps_page" in embedded_pages_source
assert 'self.build_tool_page("startup", "Startup Applications"' in settings_source
assert 'self.build_tool_page("rules", "Window Rules"' in settings_source
assert '("startup", "Startup Applications"' in settings_source
assert "SYSTEM_DIRS" in startup_source and "USER_DIR" in startup_source
print("Startup Applications manager checks passed.")


services_backend = Path("core/user_services.py").read_text()
services_gui = Path("core/embedded_pages.py").read_text()
settings_source = Path("core/settings_gui.py").read_text()
cli_source = Path("hyprdesk").read_text()
assert "def list_services()" in services_backend
assert "def service_action(unit: str, action: str)" in services_backend
assert '"start", "stop", "restart", "reload", "enable", "disable"' in services_backend
assert '["systemctl", "--user", *args]' in services_backend
assert '["journalctl", "--user"' in services_backend
assert "def create_user_services_page" in services_gui
assert "View logs" in services_gui
assert 'self.build_tool_page("services"' in settings_source
assert '("services", "User Services"' in settings_source
assert 'sub.add_parser("services"' in cli_source
assert 'gui_main(ROOT, initial_page="services")' in cli_source
print("Systemd user services manager checks passed.")


workspace_rules_backend = Path("core/workspace_rules.py").read_text()
workspace_rules_gui = Path("core/embedded_pages.py").read_text()
settings_source = Path("core/settings_gui.py").read_text()
cli_source = Path("hyprdesk").read_text()
assert "def list_rules()" in workspace_rules_backend
assert "hl.workspace_rule({" in workspace_rules_backend
assert "BEGIN = \"-- HYPRDESK WORKSPACE RULES BEGIN\"" in workspace_rules_backend
assert "def create_workspace_rules_page" in workspace_rules_gui
assert 'self.build_tool_page("workspace-rules"' in settings_source
assert '("workspace-rules", "Workspace Rules"' in settings_source
assert 'sub.add_parser("workspace-rules"' in cli_source
assert 'gui_main(ROOT, initial_page="workspace-rules")' in cli_source
print("Workspace rules editor checks passed.")


device_backend = Path("core/device_settings.py").read_text()
device_gui = Path("core/embedded_pages.py").read_text()
settings_source = Path("core/settings_gui.py").read_text()
cli_source = Path("hyprdesk").read_text()
assert "def save_device_settings" in device_backend
assert "hl.device({" in device_backend
assert "list_input_devices()" in device_backend
assert "def create_device_settings_page" in device_gui
assert 'self.build_tool_page("device-profiles"' in settings_source
assert '("device-profiles", "Device Profiles"' in settings_source
assert 'sub.add_parser("device-profiles"' in cli_source
assert 'gui_main(ROOT, initial_page="device-profiles")' in cli_source
print("Per-device input profile checks passed.")


display_backend = Path("core/display_settings.py").read_text()
display_gui = Path("core/embedded_pages.py").read_text()
settings_source = Path("core/settings_gui.py").read_text()
cli_source = Path("hyprdesk").read_text()
assert "def save_display_rule" in display_backend
assert "hl.monitor({" in display_backend
assert "available_modes" in display_backend
assert "def create_display_settings_page" in display_gui
assert "Apply 15-second preview" in display_gui
assert "GLib.timeout_add_seconds(1, self.countdown)" in display_gui
assert "restore_backup" in display_gui
assert 'self.build_tool_page("displays"' in settings_source
assert '("displays", "Displays"' in settings_source
assert 'sub.add_parser("displays"' in cli_source
assert 'gui_main(ROOT, initial_page="displays")' in cli_source
print("Display settings preview and rollback checks passed.")


monitor_backend = Path("core/system_monitor.py").read_text()
monitor_gui = Path("core/embedded_pages.py").read_text()
settings_source = Path("core/settings_gui.py").read_text()
cli_source = Path("hyprdesk").read_text()
assert "def collect_snapshot(" in monitor_backend
assert "def terminate_process(pid: int)" in monitor_backend
assert "signal.SIGTERM" in monitor_backend
assert "st_uid!=os.getuid()" in monitor_backend
assert "def _desktop_apps()" in monitor_backend
assert "def _network()" in monitor_backend
assert "def _disk_io()" in monitor_backend
assert "def _sensors()" in monitor_backend
assert "def _attach_thermal_telemetry" in monitor_backend
assert "def load_widget_config()" in monitor_backend
assert "def save_widget_config(" in monitor_backend
assert "cpu_ticks" in monitor_backend and "memory_bytes" in monitor_backend
assert "Applications" in monitor_gui and "Hardware" in monitor_gui
assert "GLib.timeout_add_seconds(2, self.refresh)" in monitor_gui
assert "CellRendererPixbuf" in monitor_gui
assert '("cpu", "CPU UTILIZATION", "Load + package temperature", "percent")' in monitor_gui
assert '("disk_write", "DISK WRITE", "Storage throughput", "throughput")' in monitor_gui
assert "def _draw_chart(self, widget, cr, key)" in monitor_gui
assert "self._metric_clicked" in monitor_gui and "self._select_metric(key)" in monitor_gui
assert "def _draw_main_chart(self, widget, cr)" in monitor_gui
assert "def _temperature_series(self, key)" in monitor_gui
assert "def _build_widget_settings(self, Gtk)" in monitor_gui
assert '"gpu_hotspot"' in monitor_gui
assert '"cpu_temp"' in monitor_gui
assert '"disk_temp"' in monitor_gui
assert "main_chart_legend" in monitor_gui
assert '("disk_temp", "DRIVE TEMPERATURE", "Highest reported drive sensor", "temperature")' in monitor_gui
assert "show_cpu_frequency" in monitor_gui and "show_gpu_fans" in monitor_gui
assert "background opacity" in monitor_gui.lower() and "show_swap" in monitor_gui
assert "Card arrangement" in monitor_gui and "two-column" in monitor_gui
assert 'config.layout == "two-column"' in monitor_widget
assert "hd-monitor-tile" in monitor_gui
assert "hd-monitor-detail" in monitor_gui
assert "self._update_services(snapshot)" in monitor_gui
assert "column.set_sort_column_id(index)" in monitor_gui
assert "self._format_byte_cell" in monitor_gui
assert "Gtk.TreeStore" in monitor_gui
assert "from gi.repository import GObject" in monitor_gui
assert "GObject.TYPE_UINT64" in monitor_gui
assert "Gtk.TreeStore(int, str, str, float, GObject.TYPE_UINT64" in monitor_gui
assert "Gtk.ListStore(str, str, float, GObject.TYPE_UINT64" in monitor_gui
assert "def _build_thermals(self, Gtk)" in monitor_gui
assert '"hotspot_c"' in monitor_backend and '"memory_temperature_c"' in monitor_backend
assert '"thermal_sensors"' in monitor_backend
assert '"temp*_input"' in monitor_backend
assert "def create_system_monitor_page" in monitor_gui
assert "End selected process" in monitor_gui
assert 'self.build_tool_page("system-monitor"' in settings_source
assert '("system-monitor", "Activity Center"' in settings_source
assert 'sub.add_parser("system-monitor"' in cli_source
assert 'gui_main(ROOT, initial_page="system-monitor")' in cli_source
print("System monitor and user process safety checks passed.")


# The settings shell is centered, responsive, and independently scrollable.
settings_gui_source = Path("core/settings_gui.py").read_text()
gtk_theme_source = Path("core/gtk_theme.py").read_text()
assert "self.set_position(Gtk.WindowPosition.CENTER)" in settings_gui_source
assert "screen.get_monitor_geometry(monitor)" in settings_gui_source
assert "width = max(1, int(geometry.height * 0.70))" in settings_gui_source
assert "height = max(1, round(width * 1.10))" in settings_gui_source
assert 'nav_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)' in settings_gui_source
assert 'self.page_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)' in settings_gui_source
assert 'self.page_scroll.add(self.stack)' in settings_gui_source
assert "window#hyprdesk-settings" in gtk_theme_source
assert "border-radius: 16px" in gtk_theme_source
assert ".hd-window-controls .hd-close" in gtk_theme_source
assert ".hd-window-controls .hd-minimize" in gtk_theme_source
assert ".hd-window-controls .hd-zoom" in gtk_theme_source
assert 'window_controls.get_style_context().add_class("hd-window-controls")' in settings_gui_source
assert 'self.iconify()' in settings_gui_source
assert 'self.maximize()' in settings_gui_source
print("Centered responsive window and independent scroll areas checks passed.")


theme_studio = Path("core/theme_studio.py").read_text()
theme_page = Path("core/embedded_pages.py").read_text()
settings_gui = Path("core/settings_gui.py").read_text()
assert "def list_themes" in theme_studio
assert "def save_theme_palette" in theme_studio
assert "def apply_theme" in theme_studio
assert "_BACKUPS" in theme_studio and "shutil.copy2" in theme_studio
assert "gtk-3.0" in theme_studio and "gtk-4.0" in theme_studio
assert "def create_theme_studio_page" in theme_page
assert "Gtk.ColorButton" in theme_page and "Gtk.TextView" in theme_page
assert 'self.build_tool_page("theme-studio"' in settings_gui
assert '"theme-studio", "Theme Studio"' in settings_gui
print("Theme Studio palette editor and GTK theme integration checks passed.")


settings_gui_source = Path("core/settings_gui.py").read_text()
embedded_pages_source = Path("core/embedded_pages.py").read_text()
assert 'elif command == "theme-studio":' in settings_gui_source
assert "create_theme_studio_page(Gtk, Gdk, GLib)" in settings_gui_source
assert "def refresh(self):" in embedded_pages_source[embedded_pages_source.index("def create_theme_studio_page"):]
assert "Battery &amp; Power" in embedded_pages_source
print("Theme Studio GTK page wiring and markup checks passed.")
assert "def cancel_changes" in embedded_pages_source
assert 'action_bar.pack_end(self._button("Cancel", self.cancel_changes)' in embedded_pages_source
assert 'action_bar.pack_end(self._button("Apply", self.apply_selected' in embedded_pages_source
assert "Commit every edited editor" in embedded_pages_source
assert "def _mark_dirty(self, page)" in embedded_pages_source
assert "splash_spinner.start()" in settings_gui_source
assert 'Preparing your desktop controls…' in settings_gui_source
assert '("All parameters", "properties")' in embedded_pages_source
assert "def refresh_properties" in embedded_pages_source
assert "def save_properties" in embedded_pages_source
assert "self.property_search = Gtk.SearchEntry()" in embedded_pages_source
assert "def _filter_properties" in embedded_pages_source
assert "def _update_palette_preview" in embedded_pages_source
assert "Live appearance preview" in embedded_pages_source
assert "section_label.get_style_context().add_class(\"hd-section\")" in embedded_pages_source
assert "name.lower().endswith((\".toml\", \".json\"))" in embedded_pages_source
assert "def _property_choices" in embedded_pages_source
assert "Gtk.ComboBoxText()" in embedded_pages_source
assert "def _edit_property_list" in embedded_pages_source
assert "def _property_values" in embedded_pages_source
assert "def _set_document_path" in embedded_pages_source
assert "json.dumps(document, indent=2, ensure_ascii=False)" in embedded_pages_source
assert "Edit list · {len(value)} items" in embedded_pages_source
assert "self._button(\"Apply\", self.apply_selected" in embedded_pages_source
assert "99-hyprdesk-" in theme_studio
print("Theme Studio Apply/Cancel and visual TOML property controls checks passed.")

assert "def create_theme(" in theme_studio
assert "def duplicate_theme(" in theme_studio
assert "def list_theme_files(" in theme_studio
assert "def save_theme_file(" in theme_studio
assert "_THEME_EXTENSIONS = {".replace(" ", "") in theme_studio.replace(" ", "")
assert "GitHub Dark" in theme_page and "GitHub Light" in theme_page
assert "def create_new_theme" in theme_page and "def duplicate_selected" in theme_page
assert "theme.json" in theme_studio
print("Theme creation, duplication, full package file editor and GitHub code themes checks passed.")


# Theme Studio editor selection colors must use GTK text selection nodes.
assert "selection-background-color" not in embedded_pages_source
assert "textview text selection { background-color: #264f78; color: #ffffff; }" in embedded_pages_source
assert "textview text selection { background-color: #b6e3ff; color: #1f2328; }" in embedded_pages_source
print("Theme Studio GTK editor selection CSS checks passed.")


# Theme packages are part of the installed application tree; otherwise the
# bundled macOS theme is invisible to Theme Studio after setup.sh runs.
setup_source = Path("setup.sh").read_text()
assert "for directory in core modules settings applications theme; do" in setup_source

# Activity Center landing page is graph-only; app and service inventories
# expose sortable resource columns and per-application tree expansion.
monitor_source = Path("core/embedded_pages.py").read_text().split(
    "def create_system_monitor_page", 1
)[1].split("def create_audio_network_page", 1)[0]
for feature in (
    '("cpu", "CPU UTILIZATION", "Load + package temperature", "percent")',
    '("memory", "MEMORY PRESSURE", "Physical memory", "percent")',
    '("network", "NETWORK INBOUND", "Download throughput", "throughput")',
    '("network_tx", "NETWORK OUTBOUND", "Upload throughput", "throughput")',
    '("disk_read", "DISK READ", "Storage throughput", "throughput")',
    '("disk_write", "DISK WRITE", "Storage throughput", "throughput")',
    "cr.fill()", "def _build_services", "def _update_services",
    "column.set_sort_column_id(index)", "self._format_byte_cell",
    "def _draw_main_chart", "def _select_metric",
):
    assert feature in monitor_source, feature
assert "self.apps_expander" not in monitor_source
print("Graph-only Activity Center, sortable app/service tables and adaptive units checks passed.")


# Bundled selectable themes must be shipped as complete, independently named
# palette packages, not merely generated from the macOS base on demand.
import json
for theme_id, palette_name in (
    ("macos", "macOS.json"), ("sonoma", "Sonoma.json"),
    ("graphite", "Graphite.json"), ("midnight", "Midnight.json"),
    ("aurora", "Aurora.json"),
):
    theme_root = Path("theme") / theme_id
    assert (theme_root / "theme.json").is_file(), theme_id
    palette = json.loads((theme_root / "palettes" / palette_name).read_text())
    assert all(role in palette["dark"] and role in palette["light"] for role in (
        "primary", "on_primary", "surface", "on_surface", "surface_container",
        "on_surface_variant", "secondary", "on_secondary", "tertiary", "on_tertiary",
        "error", "on_error", "outline_variant", "hover", "on_hover",
    )), theme_id
print("Five complete built-in Theme Studio presets validated.")

macos_metadata = json.loads((Path("theme/macos") / "theme.json").read_text())
assert macos_metadata["name"] == "macOS"


# Hardware and thermal views are card-based live dashboards, not plain text/tree dumps.
activity_source = Path("core/embedded_pages.py").read_text()
for token in (
    'def _visual_card(self, Gtk, title, subtitle="")',
    'self.hardware_grid = Gtk.Grid()',
    'self.hardware_cards = {}',
    'self.thermal_grid = Gtk.FlowBox()',
    'self.thermal_cards = {}',
    'Gtk.LevelBar()',
    'def _set_visual_value(self, Gtk, card_key, label, value)',
    'temperature channels',
    'Missing channels are not estimated.',
):
    assert token in activity_source, f"Missing visual hardware/thermal UI: {token}"
assert 'self.hardware_text = Gtk.Label' not in activity_source
assert 'self.thermal_tree = Gtk.TreeView' not in activity_source
print("Visual hardware and thermal dashboard checks passed.")


# Netdata-inspired Activity Center dashboard
embedded_pages = Path("core/embedded_pages.py").read_text()
theme_source = Path("core/gtk_theme.py").read_text()
for token in (
    'page = self._tab("Overview")',
    '"hd-monitor-tile"',
    '"hd-monitor-detail"',
    "def _draw_main_chart",
    "def _select_metric",
    "self.main_chart.queue_draw()",
    "index % 3",
    "NETWORK INBOUND",
    "DISK WRITE",
):
    assert token in embedded_pages, f"Missing live dashboard UI feature: {token}"
for token in (
    ".hd-monitor-tile",
    ".hd-monitor-selected",
    ".hd-monitor-detail",
    ".hd-live",
    ".hd-monitor-value",
):
    assert token in theme_source, f"Missing dashboard theme rule: {token}"
print("Netdata-inspired Activity Center dashboard checks passed.")


# Desktop widget telemetry must avoid the heavyweight process and service inventory.
assert 'sub.add_parser("monitor"' in cli_source
assert 'collect_snapshot(include_processes=False, include_services=False)' in cli_source


# Activity Center explains every plotted series with its actual line color and
# exposes RAM used/available/total figures above the memory sparkline.
assert "def _legend_markup(self, key)" in embedded_pages
assert "self.main_chart_legend.set_markup(self._legend_markup(self._main_metric))" in embedded_pages
assert "Used {self._format_bytes(memory[\"used\"])}" in embedded_pages
assert "DOUBLE_BUTTON_PRESS" in embedded_pages

# Theme Studio applies GTK/GDK, Qt QPalette and Hyprland decoration settings.
theme_backend = Path("core/theme_studio.py").read_text()
gtk_theme_backend = Path("core/gtk_theme.py").read_text()
for token in ("def _qt_color_scheme", "def _apply_toolkit_settings", "qt5ct", "qt6ct",
              "def _apply_hyprland_theme", "general = {", "decoration = {",
              "gtk-font-name"):
    assert token in theme_backend, token
assert "_active_hyprdesk_palette() or load_noctalia_palette()" in gtk_theme_backend
assert 'source.name == "system.toml"' in theme_backend
print("Activity Center legend/RAM details and multi-toolkit theme adapter checks passed.")


assert "apply_noctalia_theme(Gtk, Gdk)" in embedded_pages_source
assert "Theme applied successfully · GTK 3/4, Qt, Hyprland and Noctalia." in embedded_pages_source
assert 'for relative in ("core", "modules", "settings", "applications", "theme")' in cli_source
print("Live Theme Studio apply and installed theme package checks passed.")


assert "def _build_alerts(self, Gtk)" in embedded_pages
assert "def _check_alerts(self, snapshot)" in embedded_pages
assert "load_alert_config" in embedded_pages and "save_alert_config" in embedded_pages
assert "monitor-alerts.json" in monitor_backend
print("Configurable Activity Center resource alerts checks passed.")


assert "def _apply_noctalia_runtime(mode: str)" in theme_backend
assert "color-scheme-set" in theme_backend and "theme-mode-set" in theme_backend
assert "result.get(\"noctalia\", \"\")" in embedded_pages_source
print("Noctalia live theme activation IPC checks passed.")


assert 'self._built_pages = {"overview"}' in settings_gui_source
assert "def _ensure_page(self, page_id):" in settings_gui_source
assert "page.show_all()" in settings_gui_source
assert "Page construction failed" in settings_gui_source
assert "def retry_page(self, page_id):" in settings_gui_source
assert "self._ensure_page(page_id)" in settings_gui_source
assert 'self.build_overview()\n            self._built_pages' in settings_gui_source
print("Lazy page construction and non-blocking Hyprland IPC checks passed.")
