#!/usr/bin/env bash
set -Eeuo pipefail

STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}"
MARKER="$STATE_HOME/hyprdesk/visual-keybind-manager.enabled"

case "${1:-enable}" in
    enable)
        command -v hyprctl >/dev/null 2>&1 || {
            printf '%s\n' "Visual Keybind Manager requires hyprctl." >&2
            exit 1
        }
        python3 -c 'import gi; gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")' >/dev/null 2>&1 || {
            printf '%s\n' "The visual editor requires python-gobject and GTK 3." >&2
            exit 1
        }
        mkdir -p "$(dirname -- "$MARKER")"
        hyprdesk keybind install
        printf '%s\n' enabled > "$MARKER"
        printf '%s\n' "Visual Keybind Manager enabled."
        ;;
    disable|uninstall)
        hyprdesk keybind uninstall
        rm -f -- "$MARKER"
        printf '%s\n' "Visual Keybind Manager disabled."
        ;;
    *)
        printf 'Usage: %s [enable|disable]\n' "$0" >&2
        exit 2
        ;;
esac
