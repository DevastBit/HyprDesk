#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
BIN="${1:-$ROOT/target/release/hyprdesk}"
LOCK="$ROOT/Cargo.lock"

if [[ ! -f "$LOCK" ]]; then
  echo "FAIL: Cargo.lock not found." >&2
  exit 2
fi

if grep -Eiq '^name = "(gtk|gtk4|gtk-sys|gtk4-sys|glib|glib-sys|gio|gio-sys|gdk|gdk4|gdk-sys|gobject|gobject-sys|pango|atk)(-|")' "$LOCK"; then
  echo "FAIL: GTK-family Rust crates found in Cargo.lock:" >&2
  grep -Ein '^name = "(gtk|gtk4|gtk-sys|gtk4-sys|glib|glib-sys|gio|gio-sys|gdk|gdk4|gdk-sys|gobject|gobject-sys|pango|atk)(-|")' "$LOCK" >&2
  exit 1
fi

echo "PASS: Cargo.lock contains no GTK/GLib/GDK/GIO/GObject/Pango/ATK crates."

if [[ ! -x "$BIN" ]]; then
  echo "Binary not found at: $BIN"
  echo "Build first with: cargo build --release --workspace --locked"
  exit 0
fi

if ! command -v ldd >/dev/null 2>&1; then
  echo "SKIP: ldd is unavailable; binary linkage could not be inspected."
  exit 0
fi

LINKS="$(ldd "$BIN" 2>&1 || true)"
if grep -Eiq 'lib(gtk|gdk|glib|gio|gobject|pango|atk)[^[:space:]]*\.so' <<<"$LINKS"; then
  echo "FAIL: GTK-family shared library found in the binary link map:" >&2
  grep -Ei 'lib(gtk|gdk|glib|gio|gobject|pango|atk)[^[:space:]]*\.so' <<<"$LINKS" >&2
  exit 1
fi

echo "PASS: no GTK-family shared libraries are linked by the application binary."
