#!/usr/bin/env sh
# Installs the macOS theme into your Noctalia config directory.
#   ./install.sh                 theme + palette
#   ./install.sh --with-plugin   also route control-center/clock clicks to NoctaliaPanel
# Existing files are kept as <name>.bak before being replaced.
set -eu
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="${NOCTALIA_CONFIG_HOME:-${XDG_CONFIG_HOME:-$HOME/.config}/noctalia}"

put() {  # put <source> <target>
  mkdir -p "$(dirname "$2")"
  if [ -e "$2" ]; then cp "$2" "$2.bak"; echo "backup: $2.bak"; fi
  cp "$1" "$2"; echo "installed: $2"
}

put "$SRC/palettes/macOS.json" "$DEST/palettes/macOS.json"
put "$SRC/macos.toml"          "$DEST/macos.toml"
[ "${1:-}" = "--with-plugin" ] && put "$SRC/macos-plugin.toml" "$DEST/macos-plugin.toml"
echo "Done. Noctalia hot-reloads config; if a value looks ignored, check ~/.local/state/noctalia/settings.toml (GUI overrides win)."
