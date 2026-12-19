# HyprDesk

A lightweight Rust + GTK4 desktop companion for Hyprland, designed to coexist with Noctalia.

## Current milestone
The initial GTK4 UI shell is implemented with a FluidWin-inspired glass visual language: layered translucent surfaces, soft highlights, rounded cards, graphite canvas, cool lavender and aqua accents.

FluidWin is visual inspiration only; its Windows-only rendering code is not ported. See [GTK4 adaptation notes](docs/design/FLUIDWIN_GTK4_IMPLEMENTATION.md).

## Build on Arch Linux
```bash
sudo pacman -S --needed rust gtk4 pkgconf
cargo run
```

## Advanced networking research\nFour-language guides and technical design (Hysteria 2, VLESS + REALITY, AmneziaWG, MASQUE, DNS routing, Proxy vs Global TUN, leak protection, NekoBox+ WARP/MASQUE and AetherST):\n- [English](docs/networking/README_EN.md)\n- [فارسی](docs/networking/README_FA.md)\n- [Русский](docs/networking/README_RU.md)\n- [中文](docs/networking/README_ZH.md)\n- [Networking implementation task board](docs/networking/TASKS.md)\n\n## Principles
- Hyprland + Noctalia first; do not replace the existing shell.
- Real system state only; no fake metrics or controls.
- Safe config edits with backup, validation, apply, reload and rollback.
- Keep code and docs in English.
- See `AGENTS.md` and `docs/project/TASKS.md`.
