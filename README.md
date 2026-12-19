# HyprDesk

A lightweight Rust + GTK4 desktop companion for Hyprland, designed to coexist with Noctalia.

## Current milestone

The GTK4 shell includes Home, sidebar navigation, Fluid Glass dark/light themes, a Theme Studio toggle, persistent theme selection, and explicit pending states for integrations not yet implemented. Theme CSS is embedded through GResource and does not depend on the process working directory.

FluidWin is visual inspiration only; its Windows-specific rendering code is not ported. See [GTK4 adaptation notes](docs/design/FLUIDWIN_GTK4_IMPLEMENTATION.md).

## Build on Arch Linux

```bash
sudo pacman -S --needed rust gtk4 pkgconf glib2
cargo run
```

`glib-compile-resources` is provided by `glib2` and used by `build.rs`.

## Project status

- [P0 UI foundation delivery](docs/project/P0_DELIVERY.md)
- [Task board](docs/project/TASKS.md)
- [Roadmap](docs/project/ROADMAP.md)
- [AI engineering rules](AGENTS.md)

## Principles

- Hyprland + Noctalia first; do not replace the existing shell.
- Real system state only; no fake metrics or controls.
- Safe config edits must use backup, validation, apply, reload, verification and rollback.
- Keep code and docs in English.

## P1 core integration

Hyprland IPC and config-management core implementation snapshot: [P1 delivery notes](docs/project/P1_CORE_DELIVERY.md). Core diagnostics command: `cargo run -p hyprdesk-core --bin hyprdesk-core-check`.
