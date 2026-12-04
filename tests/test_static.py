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
