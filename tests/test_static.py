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
assert any(entry["id"] == "dashboard" for entry in dashboard_manifest["panel"])
assert any(entry["id"] == "dashboard" for entry in dashboard_manifest["shortcut"])
assert "noctalia.runAsync" in dashboard_panel
assert '"hyprdesk", "module", "list", "--json"' in dashboard_panel
assert "noctalia.togglePanel" in Path(
    "modules/noctalia-dashboard/plugins/hyprdesk/shortcut.luau"
).read_text()
assert "[[service]]" not in Path(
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
