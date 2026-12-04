#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_ID="devastbit/hyprdesk"
DATA_HOME="${NOCTALIA_DATA_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}}"
STATE_HOME="${NOCTALIA_STATE_HOME:-${XDG_STATE_HOME:-$HOME/.local/state}}"
PLUGIN_DIR="$DATA_HOME/noctalia/plugins/hyprdesk"
MARKER="$STATE_HOME/noctalia/hyprdesk/noctalia-dashboard.enabled"

die() { printf 'hyprdesk-noctalia-dashboard: %s\n' "$*" >&2; exit 1; }

restore_previous_plugin() {
    rm -rf -- "$PLUGIN_DIR"
    if [[ -n "${backup:-}" && -e "$backup" ]]; then
        mv -- "$backup" "$PLUGIN_DIR"
        backup=""
    fi
    noctalia msg config-reload >/dev/null 2>&1 || true
}

enable_plugin() {
    command -v noctalia >/dev/null 2>&1 || die "Noctalia command was not found."
    command -v python3 >/dev/null 2>&1 || die "Python 3 was not found."
    noctalia msg status >/dev/null 2>&1 || die "Noctalia is not running; start the shell and retry."
    [[ -f "$ROOT/plugins/hyprdesk/plugin.toml" ]] || die "The HyprDesk plugin manifest is missing from $ROOT/plugins/hyprdesk."

    mkdir -p "$(dirname -- "$MARKER")" "$(dirname -- "$PLUGIN_DIR")"
    if [[ -e "$PLUGIN_DIR" && ! -f "$MARKER" ]]; then
        die "Refusing to overwrite an unmanaged plugin directory: $PLUGIN_DIR"
    fi

    local stage backup
    stage="$(mktemp -d "${PLUGIN_DIR}.stage.XXXXXX")"
    backup=""

    cp -a -- "$ROOT/plugins/hyprdesk/." "$stage/"
    python3 - "$stage/plugin.toml" <<'PY'
import pathlib
import sys
import tomllib
manifest = pathlib.Path(sys.argv[1])
data = tomllib.loads(manifest.read_text(encoding="utf-8"))
if data.get("id") != "devastbit/hyprdesk":
    raise SystemExit("Plugin manifest id must be devastbit/hyprdesk.")
if data.get("plugin_api") != 56:
    raise SystemExit("Plugin manifest must target Noctalia plugin API 56.")
for entry in data.get("panel", []) + data.get("shortcut", []):
    path = manifest.parent / entry.get("entry", "")
    if not path.is_file():
        raise SystemExit(f"Missing plugin entry file: {path.name}")
PY

    if [[ -e "$PLUGIN_DIR" ]]; then
        backup="$(mktemp -d "${PLUGIN_DIR}.backup.XXXXXX")"
        rmdir -- "$backup"
        mv -- "$PLUGIN_DIR" "$backup"
    fi
    if ! mv -- "$stage" "$PLUGIN_DIR"; then
        if [[ -n "$backup" && -e "$backup" ]]; then mv -- "$backup" "$PLUGIN_DIR"; backup=""; fi
        rm -rf -- "$stage"
        die "Could not install the HyprDesk plugin files."
    fi
    stage=""

    # Noctalia discovers local plugin manifests during config reload.
    if ! noctalia msg config-reload; then
        restore_previous_plugin
        die "Noctalia could not reload its config after installing the plugin."
    fi

    if ! noctalia msg plugins enable "$PLUGIN_ID"; then
        restore_previous_plugin
        die "Noctalia could not enable $PLUGIN_ID from its local plugin directory."
    fi

    local plugin_list
    if ! plugin_list="$(noctalia msg plugins list 2>&1)"; then
        noctalia msg plugins disable "$PLUGIN_ID" >/dev/null 2>&1 || true
        restore_previous_plugin
        die "Could not verify the Noctalia plugin list: $plugin_list"
    fi
    if ! grep -Fq "$PLUGIN_ID" <<< "$plugin_list"; then
        printf '%s\n' "$plugin_list" >&2
        noctalia msg plugins disable "$PLUGIN_ID" >/dev/null 2>&1 || true
        restore_previous_plugin
        die "Noctalia did not report $PLUGIN_ID after config reload and enable."
    fi

    printf '%s\n' enabled > "$MARKER"
    [[ -n "$backup" && -e "$backup" ]] && rm -rf -- "$backup"
    backup=""
    printf '%s\n' "HyprDesk plugin installed and enabled from $PLUGIN_DIR."
    printf '%s\n' "$plugin_list"
}

disable_plugin() {
    command -v noctalia >/dev/null 2>&1 || die "Noctalia command was not found."
    noctalia msg status >/dev/null 2>&1 || die "Noctalia is not running. Start Noctalia before disabling the dashboard."
    [[ -f "$MARKER" ]] || die "No HyprDesk dashboard installation marker found; refusing to remove unowned files."

    noctalia msg plugins disable "$PLUGIN_ID" >/dev/null || die "Noctalia could not disable $PLUGIN_ID."
    rm -rf -- "$PLUGIN_DIR"
    rm -f -- "$MARKER"
    noctalia msg config-reload >/dev/null 2>&1 || true
    printf '%s\n' "HyprDesk dashboard disabled and its managed local plugin files removed."
}

case "${1:-enable}" in
    enable) enable_plugin ;;
    disable|uninstall) disable_plugin ;;
    *) printf 'Usage: %s [enable|disable]\n' "$0" >&2; exit 2 ;;
esac
