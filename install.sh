#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}"
HYPR_DIR="$CONFIG_HOME/hypr"
HYPR_MAIN="$HYPR_DIR/hyprland.lua"
MODULE="$HYPR_DIR/noctalia-window-zoom.lua"
STATE_DIR="$STATE_HOME/noctalia-window-zoom"
STATUS="$STATE_DIR/installed"
SETTINGS="$CONFIG_HOME/hyprdesk/modules/window-zoom.toml"
BEGIN_MARKER="-- >>> noctalia-window-zoom managed import >>>"
END_MARKER="-- <<< noctalia-window-zoom managed import <<<"

die() { printf 'noctalia-window-zoom: %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || die "Missing dependency: $1"; }

render_module() {
    python3 - "$ROOT/window-zoom.lua" "$MODULE" "$SETTINGS" <<'PY'
import os
import pathlib
import sys
import tomllib

source_path, output_path, settings_path = map(pathlib.Path, sys.argv[1:])
values = {
    "switcher_timeout_ms": 120000,
    "maximize_on_selection": True,
    "restore_keybind": "SUPER + M",
}
if settings_path.is_file():
    with settings_path.open("rb") as stream:
        values.update(tomllib.load(stream).get("settings", {}))
timeout = values["switcher_timeout_ms"]
if isinstance(timeout, bool) or not isinstance(timeout, int) or not 5000 <= timeout <= 180000:
    raise SystemExit("Invalid switcher_timeout_ms; expected an integer from 5000 to 180000.")
maximize = values["maximize_on_selection"]
if not isinstance(maximize, bool):
    raise SystemExit("Invalid maximize_on_selection; expected true or false.")
keybind = values["restore_keybind"]
if keybind not in ("SUPER + M", "SUPER + SHIFT + M", "SUPER + ALT + M"):
    raise SystemExit("Invalid restore_keybind.")
source = source_path.read_text(encoding="utf-8")
replacements = {
    "@@SWITCHER_TIMEOUT_MS@@": str(timeout),
    "@@MAXIMIZE_ON_SELECTION@@": str(maximize).lower(),
    "@@RESTORE_KEYBIND@@": keybind,
}
for marker, value in replacements.items():
    if marker not in source:
        raise SystemExit(f"Missing template marker: {marker}")
    source = source.replace(marker, value)
output_path.write_text(source, encoding="utf-8")
os.chmod(output_path, 0o644)
PY
}

write_managed_import() {
    python3 - "$HYPR_MAIN" "$MODULE" "$BEGIN_MARKER" "$END_MARKER" <<'PY'
import json, os, pathlib, sys, tempfile
config_path, module_path, begin, end = sys.argv[1:]
path = pathlib.Path(config_path)
lines = path.read_text().splitlines()
if begin in lines or end in lines:
    if lines.count(begin) != 1 or lines.count(end) != 1:
        raise SystemExit("Managed import markers are duplicated; config left untouched.")
    start, finish = lines.index(begin), lines.index(end)
    if start >= finish:
        raise SystemExit("Managed import markers are out of order; config left untouched.")
    del lines[start:finish + 1]
load_line = "dofile(" + json.dumps(module_path) + ")"
if load_line in lines:
    raise SystemExit("An unmanaged import of this module already exists; config left untouched.")
if lines and lines[-1].strip():
    lines.append("")
lines.extend([begin, load_line, end])
updated = "\n".join(lines) + "\n"
fd, temporary = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
try:
    with os.fdopen(fd, "w") as stream:
        stream.write(updated)
    os.chmod(temporary, path.stat().st_mode)
    os.replace(temporary, path)
finally:
    if os.path.exists(temporary):
        os.unlink(temporary)
PY
}

remove_managed_import() {
    python3 - "$HYPR_MAIN" "$BEGIN_MARKER" "$END_MARKER" <<'PY'
import os, pathlib, sys, tempfile
path = pathlib.Path(sys.argv[1])
begin, end = sys.argv[2:]
lines = path.read_text().splitlines()
if begin not in lines and end not in lines:
    raise SystemExit("Managed import markers are missing; config left untouched.")
if lines.count(begin) != 1 or lines.count(end) != 1:
    raise SystemExit("Managed import markers are duplicated; config left untouched.")
start, finish = lines.index(begin), lines.index(end)
if start >= finish:
    raise SystemExit("Managed import markers are out of order; config left untouched.")
del lines[start:finish + 1]
while start < len(lines) and not lines[start].strip():
    del lines[start]
updated = "\n".join(lines) + ("\n" if lines else "")
fd, temporary = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
try:
    with os.fdopen(fd, "w") as stream:
        stream.write(updated)
    os.chmod(temporary, path.stat().st_mode)
    os.replace(temporary, path)
finally:
    if os.path.exists(temporary):
        os.unlink(temporary)
PY
}

install_feature() {
    need python3
    need hyprctl
    need noctalia
    [[ -f "$HYPR_MAIN" ]] || die "Expected Hyprland Lua config: $HYPR_MAIN"
    noctalia msg status >/dev/null 2>&1 || die "Noctalia IPC is unavailable; start Noctalia first."
    if [[ ! -f "$STATUS" && ( -e "$MODULE" || -L "$MODULE" ) ]]; then
        die "Refusing to overwrite an unmanaged file: $MODULE"
    fi

    mkdir -p "$HYPR_DIR" "$STATE_DIR"
    local config_backup module_backup had_module=0
    config_backup="$(mktemp)"
    module_backup="$(mktemp)"
    cp -p -- "$HYPR_MAIN" "$config_backup"
    if [[ -e "$MODULE" ]]; then
        cp -p -- "$MODULE" "$module_backup"
        had_module=1
    fi

    if ! render_module; then
        rm -f -- "$config_backup" "$module_backup"
        die "Could not render module from its settings."
    fi
    if ! write_managed_import; then
        if (( had_module )); then cp -p -- "$module_backup" "$MODULE"; else rm -f -- "$MODULE"; fi
        rm -f -- "$config_backup" "$module_backup"
        die "Could not update Hyprland config."
    fi
    if ! hyprctl reload >/dev/null 2>&1; then
        cp -p -- "$config_backup" "$HYPR_MAIN"
        if (( had_module )); then cp -p -- "$module_backup" "$MODULE"; else rm -f -- "$MODULE"; fi
        rm -f -- "$config_backup" "$module_backup"
        die "Hyprland reload failed; installation was rolled back."
    fi

    printf '%s\n' installed > "$STATUS"
    rm -f -- "$config_backup" "$module_backup"
    printf '%s\n' "Installed. Noctalia source, plugins, settings, Dock and Global Menu were not modified."
    printf '%s\n' "Alt+Tab: native Noctalia switcher, current workspace, configurable maximize."
    printf '%s\n' "Alt+Shift+Tab: reverse selection. Escape: cancel. Restore shortcut is configurable."
}

uninstall_feature() {
    need python3
    need hyprctl
    [[ -f "$STATUS" ]] || die "No installation marker found; refusing to remove unowned files."
    [[ -f "$HYPR_MAIN" ]] || die "Hyprland Lua config not found: $HYPR_MAIN"
    local config_backup
    config_backup="$(mktemp)"
    cp -p -- "$HYPR_MAIN" "$config_backup"
    if ! remove_managed_import; then
        rm -f -- "$config_backup"
        die "Could not remove managed import."
    fi
    if ! hyprctl reload >/dev/null 2>&1; then
        cp -p -- "$config_backup" "$HYPR_MAIN"
        rm -f -- "$config_backup"
        die "Hyprland reload failed; uninstall was rolled back."
    fi
    rm -f -- "$MODULE" "$STATUS" "$config_backup"
    rmdir --ignore-fail-on-non-empty "$STATE_DIR" 2>/dev/null || true
    printf '%s\n' "Uninstalled. Only the managed import, installed module and own state marker were removed."
}

case "${1:-install}" in
    install) install_feature ;;
    uninstall|remove) uninstall_feature ;;
    *) printf 'Usage: %s [install|uninstall]\n' "$0" >&2; exit 2 ;;
esac
