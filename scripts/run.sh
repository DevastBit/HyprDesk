#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if ! command -v cargo >/dev/null 2>&1; then
  echo "Error: Cargo is not available. Install or activate your existing Rust toolchain." >&2
  exit 1
fi

cargo build --release --workspace --locked
exec "$ROOT/target/release/hyprdesk" "$@"
