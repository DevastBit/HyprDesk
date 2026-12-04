#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_ID="hyprdesk-managed"
PLUGIN_ID="devastbit/hyprdesk"
STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}"
MARKER="$STATE_HOME/hyprdesk/noctalia-dashboard.enabled"

die() { printf 'hyprdesk-noctalia-dashboard: %s\n' "$*" >&2; exit 1; }

enable_plugin() {
    command -v noctalia >/dev/null 2>&1 || die "Noctalia command was not found."
    noctalia msg status >/dev/null 2>&1 || die "Noctalia is not running; start the shell and retry."
    mkdir -p "$(dirname -- "$MARKER")"

    noctalia msg plugins disable "$PLUGIN_ID" >/dev/null 2>&1 || true
    noctalia msg plugins source remove "$SOURCE_ID" >/dev/null 2>&1 || true
    noctalia msg plugins source add "$SOURCE_ID" path "$ROOT/plugins" >/dev/null         || die "Could not register the local HyprDesk plugin source."
    noctalia msg plugins enable "$PLUGIN_ID" >/dev/null         || die "Noctalia could not enable the HyprDesk dashboard plugin."
    printf '%s\n' enabled > "$MARKER"
    printf '%s\n' "HyprDesk dashboard enabled in Noctalia."
}

disable_plugin() {
    if ! command -v noctalia >/dev/null 2>&1 || ! noctalia msg status >/dev/null 2>&1; then
        die "Noctalia is not running. Start Noctalia before disabling the dashboard so its plugin source can be removed safely."
    fi
    noctalia msg plugins disable "$PLUGIN_ID" >/dev/null 2>&1 || true
    noctalia msg plugins source remove "$SOURCE_ID" >/dev/null 2>&1 || true
    rm -f -- "$MARKER"
    printf '%s\n' "HyprDesk dashboard disabled and its local Noctalia source removed."
}

case "${1:-enable}" in
    enable) enable_plugin ;;
    disable|uninstall) disable_plugin ;;
    *) printf 'Usage: %s [enable|disable]\n' "$0" >&2; exit 2 ;;
esac
