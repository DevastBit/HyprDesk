#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if ! command -v cargo >/dev/null 2>&1 || ! command -v rustc >/dev/null 2>&1; then
  echo "Error: Rust/Cargo is missing. Run ./scripts/install-arch-deps.sh first." >&2
  exit 1
fi

echo "Rust: $(rustc --version)"
cargo build --release --workspace --locked

echo
echo "Build complete: $ROOT/target/release/hyprdesk"
