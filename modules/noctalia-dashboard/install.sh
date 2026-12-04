#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_ID="devastbit/hyprdesk"
SOURCE_ID="hyprdesk-managed"
PLUGIN_SOURCE="$ROOT/plugins"
STATE_HOME="${XDG_STATE_HOME:-$HOME/.local/state}"
MARKER="$STATE_HOME/hyprdesk/noctalia-dashboard.enabled"

die() { printf 'hyprdesk-noctalia-dashboard: %s\n' "$*" >&2; exit 1; }

source_list() {
    noctalia msg plugins source list 2>&1
}

enable_plugin() {
    command -v noctalia >/dev/null 2>&1 || die "Noctalia command was not found."
    command -v python3 >/dev/null 2>&1 || die "Python 3 was not found."
    noctalia msg status >/dev/null 2>&1 || die "Noctalia is not running; start the shell and retry."
    [[ -f "$PLUGIN_SOURCE/hyprdesk/plugin.toml" ]] || die "The HyprDesk plugin manifest is missing from $PLUGIN_SOURCE."

    python3 - "$PLUGIN_SOURCE/hyprdesk/plugin.toml" <<'PY'
import pathlib
import sys
import tomllib

manifest = pathlib.Path(sys.argv[1])
data = tomllib.loads(manifest.read_text(encoding="utf-8"))
if data.get("id") != "devastbit/hyprdesk":
    raise SystemExit("Plugin manifest id must be devastbit/hyprdesk.")
if data.get("plugin_api") != 56:
    raise SystemExit("Plugin manifest must target Noctalia plugin API 56.")
for kind in ("panel", "shortcut"):
    for entry in data.get(kind, []):
        path = manifest.parent / entry.get("entry", "")
        if not path.is_file():
            raise SystemExit(f"Missing plugin entry file: {path.name}")
PY

    mkdir -p "$(dirname -- "$MARKER")"
    local sources source_created=0 plugin_list attempt
    sources="$(source_list)" || die "Could not read Noctalia plugin sources: $sources"

    if grep -Eq "^$SOURCE_ID[[:space:]]" <<< "$sources"; then
        if ! grep -Fq "$SOURCE_ID path $PLUGIN_SOURCE" <<< "$sources"; then
            die "The source name $SOURCE_ID is already used by a different path. Refusing to change it."
        fi
    else
        noctalia msg plugins source add "$SOURCE_ID" path "$PLUGIN_SOURCE" ||
            die "Noctalia rejected the HyprDesk plugin source."
        source_created=1
    fi

    sources="$(source_list)" || die "Could not verify the registered plugin source."
    grep -Fq "$SOURCE_ID path $PLUGIN_SOURCE" <<< "$sources" ||
        die "Noctalia did not register the HyprDesk source at $PLUGIN_SOURCE."

    plugin_list="$(noctalia msg plugins list 2>&1)" ||
        die "Could not read the Noctalia plugin list: $plugin_list"
    if ! grep -Fq "$PLUGIN_ID" <<< "$plugin_list"; then
        if (( source_created )); then
            noctalia msg plugins source remove "$SOURCE_ID" >/dev/null 2>&1 || true
        fi
        printf '%s\n' "$plugin_list" >&2
        die "Noctalia registered the source but did not discover its plugin manifest. Check the Noctalia log for the manifest parse error."
    fi

    if ! noctalia msg plugins enable "$PLUGIN_ID"; then
        if (( source_created )); then
            noctalia msg plugins source remove "$SOURCE_ID" >/dev/null 2>&1 || true
        fi
        die "Noctalia rejected the enable request for $PLUGIN_ID."
    fi

    plugin_list=""
    for attempt in $(seq 1 80); do
        if plugin_list="$(noctalia msg plugins list 2>&1)" &&
            grep -Eq "^(${PLUGIN_ID//\//\\/})[[:space:]].*[[:space:]]enabled([[:space:]]|$)" <<< "$plugin_list"; then
            break
        fi
        sleep 0.25
    done

    if ! grep -Eq "^(${PLUGIN_ID//\//\\/})[[:space:]].*[[:space:]]enabled([[:space:]]|$)" <<< "$plugin_list"; then
        printf '%s\n' "$plugin_list" >&2
        if (( source_created )); then
            noctalia msg plugins source remove "$SOURCE_ID" >/dev/null 2>&1 || true
        fi
        die "Timed out waiting for Noctalia to enable $PLUGIN_ID. Check the Noctalia log for the plugin runtime error."
    fi

    printf '%s\n' enabled > "$MARKER"
    printf '%s\n' "HyprDesk plugin installed and enabled from $PLUGIN_SOURCE."
    printf '%s\n' "$plugin_list"
}

disable_plugin() {
    command -v noctalia >/dev/null 2>&1 || die "Noctalia command was not found."
    noctalia msg status >/dev/null 2>&1 || die "Noctalia is not running. Start Noctalia before disabling the dashboard."
    [[ -f "$MARKER" ]] || die "No HyprDesk dashboard installation marker found; refusing to remove an unowned source."

    noctalia msg plugins disable "$PLUGIN_ID" >/dev/null ||
        die "Noctalia could not disable $PLUGIN_ID."
    noctalia msg plugins source remove "$SOURCE_ID" >/dev/null ||
        die "Noctalia could not remove the managed HyprDesk source."
    rm -f -- "$MARKER"
    printf '%s\n' "HyprDesk dashboard disabled and its managed Noctalia source removed."
}

case "${1:-enable}" in
    enable) enable_plugin ;;
    disable|uninstall) disable_plugin ;;
    *) printf 'Usage: %s [enable|disable]\n' "$0" >&2; exit 2 ;;
esac
