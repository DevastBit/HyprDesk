#!/usr/bin/env bash
set -Eeuo pipefail

if ! command -v pacman >/dev/null 2>&1; then
  echo "This dependency installer is intended for Arch Linux and Arch-based distributions." >&2
  exit 1
fi

sudo pacman -S --needed base-devel rust gtk4 pkgconf
echo
echo "Dependencies installed. Check GTK4 with: pkg-config --modversion gtk4"
