#!/usr/bin/env bash
set -Eeuo pipefail

STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}"
MARKER="$STATE_HOME/hyprdesk/window-workspace-manager.enabled"

case "${1:-enable}" in
    enable)
        command -v hyprctl >/dev/null 2>&1 || {
            printf '%s\n' "Window and Workspace Manager requires hyprctl." >&2
            exit 1
        }
        python3 -c 'import gi; gi.require_version("Gtk", "3.0")' >/dev/null 2>&1 || {
            printf '%s\n' "The visual manager requires python-gobject and GTK 3." >&2
            exit 1
        }
        mkdir -p "$(dirname -- "$MARKER")"
        printf '%s\n' enabled > "$MARKER"
        printf '%s\n' "Window and Workspace Manager enabled."
        ;;
    disable|uninstall)
        hyprdesk window restore-all
        rm -f -- "$MARKER"
        rmdir --ignore-fail-on-non-empty "$(dirname -- "$MARKER")" 2>/dev/null || true
        printf '%s\n' "Window and Workspace Manager disabled."
        ;;
    *)
        printf 'Usage: %s [enable|disable]\n' "$0" >&2
        exit 2
        ;;
esac
