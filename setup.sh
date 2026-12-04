#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
BIN_HOME="${XDG_BIN_HOME:-$HOME/.local/bin}"
TARGET="$DATA_HOME/hyprdesk"

command -v python3 >/dev/null 2>&1 || {
    printf '%s\n' "HyprDesk requires Python 3.11 or newer." >&2
    exit 1
}
python3 -c 'import tomllib' >/dev/null 2>&1 || {
    printf '%s\n' "HyprDesk requires Python 3.11 or newer (tomllib)." >&2
    exit 1
}

mkdir -p "$TARGET" "$BIN_HOME"
for directory in core modules settings; do
    if [[ -d "$ROOT/$directory" ]]; then
        rm -rf -- "$TARGET/$directory"
        cp -a -- "$ROOT/$directory" "$TARGET/$directory"
    fi
done
for filename in install.sh window-zoom.lua; do
    install -m 0644 "$ROOT/$filename" "$TARGET/$filename"
done
install -m 0755 "$ROOT/hyprdesk" "$BIN_HOME/hyprdesk"

printf 'HyprDesk manager installed to %s\n' "$BIN_HOME/hyprdesk"
case ":$PATH:" in
    *":$BIN_HOME:"*) ;;
    *) printf 'Add %s to PATH to use the hyprdesk command.\n' "$BIN_HOME" ;;
esac
printf '%s\n' "Run: hyprdesk install"
