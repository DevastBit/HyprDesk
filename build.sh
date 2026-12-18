#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if ! command -v cargo >/dev/null 2>&1; then
  echo "Error: Rust/Cargo is missing. Run ./scripts/install-arch-deps.sh first." >&2
  exit 1
fi

if ! command -v pkg-config >/dev/null 2>&1 || ! pkg-config --exists gtk4; then
  echo "Error: GTK4 development files are missing. Run ./scripts/install-arch-deps.sh first." >&2
  exit 1
fi

echo "GTK version: $(pkg-config --modversion gtk4)"
cargo build --release
echo
echo "Build complete: $ROOT/target/release/hyprdesk"
