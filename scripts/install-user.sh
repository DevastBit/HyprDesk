#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
ROOT="$(realpath "$ROOT")"
USER_BIN="$HOME/.local/bin"
APP_DIR="$HOME/.local/share/applications"

command -v cargo >/dev/null 2>&1 || {
  echo "Error: Cargo is not available. Activate your existing Rust toolchain first." >&2
  exit 1
}

cd "$ROOT"
cargo build --release --workspace --locked

mkdir -p "$USER_BIN" "$APP_DIR"

cat > "$USER_BIN/hyprdesk" <<EOF
#!/usr/bin/env bash
set -Eeuo pipefail
exec bash "$ROOT/scripts/run.sh" "\$@"
EOF
chmod 755 "$USER_BIN/hyprdesk"

sed "s|^Exec=hyprdesk$|Exec=$USER_BIN/hyprdesk|" \
  "$ROOT/hyprdesk.desktop" > "$APP_DIR/hyprdesk.desktop"

chmod 644 "$APP_DIR/hyprdesk.desktop"

echo "HyprDesk launcher updated: $USER_BIN/hyprdesk"
echo "The launcher rebuilds from this checkout before every start."
echo "No system packages were installed."
