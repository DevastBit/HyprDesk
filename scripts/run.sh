#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if [[ ! -x target/release/hyprdesk ]]; then
  "$ROOT/build.sh"
fi

exec "$ROOT/target/release/hyprdesk" "$@"
