#!/usr/bin/env bash
set -Eeuo pipefail

STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}"
MARKER="$STATE_HOME/hyprdesk/desktop-utilities.enabled"

case "${1:-enable}" in
    enable)
        if ! command -v wl-copy >/dev/null 2>&1 || ! command -v wl-paste >/dev/null 2>&1; then
            printf '%s\\n' "Desktop Utilities requires wl-clipboard (wl-copy and wl-paste)." >&2
            exit 1
        fi
        command -v grim >/dev/null 2>&1 || {
            printf '%s\n' "Desktop Utilities requires grim." >&2
            exit 1
        }
        python3 -c 'import gi; gi.require_version("Gtk", "3.0")' >/dev/null 2>&1 || {
            printf '%s\n' "The visual utilities window requires python-gobject and GTK 3." >&2
            exit 1
        }
        mkdir -p "$(dirname -- "$MARKER")"
        printf '%s\n' enabled > "$MARKER"
        printf '%s\n' "Desktop Utilities enabled. Install slurp for region screenshots."
        ;;
    disable|uninstall)
        rm -f -- "$MARKER"
        rmdir --ignore-fail-on-non-empty "$(dirname -- "$MARKER")" 2>/dev/null || true
        printf '%s\n' "Desktop Utilities disabled."
        ;;
    *)
        printf 'Usage: %s [enable|disable]\n' "$0" >&2
        exit 2
        ;;
esac
