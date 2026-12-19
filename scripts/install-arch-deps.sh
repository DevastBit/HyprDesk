#!/usr/bin/env bash
set -Eeuo pipefail

if ! command -v pacman >/dev/null 2>&1; then
  echo "This dependency installer is intended for Arch Linux and Arch-based distributions." >&2
  exit 1
fi

sudo pacman -S --needed base-devel rust pkgconf fontconfig wayland libxkbcommon libxcb libxkbcommon-x11 vulkan-icd-loader

echo
echo "Native GPUI build dependencies installed."
echo "Check the Rust toolchain with: rustc --version"
