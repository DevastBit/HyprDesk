# HyprDesk

A lightweight GTK4/Rust desktop companion for Hyprland, designed to work alongside Noctalia.

## Project status

Bootstrap documentation and architecture are being established before incremental implementation. The screenshot supplied by the project owner is the authoritative Home UI reference; do not substitute a generic dashboard.

## Principles

- Arch Linux + Hyprland first; Noctalia remains the shell.
- Rust and GTK4, with low memory overhead.
- Real functionality only; no fabricated status or metrics.
- Safe configuration changes: backup, validate, apply, reload, rollback.
- Optional system services must be detected and handled gracefully.
- Keep code and documentation in English.

See `docs/product/PRODUCT_SPEC.md`, `docs/design/UI_REFERENCE.md`, `docs/engineering/ARCHITECTURE.md`, `docs/project/TASKS.md`, and `AGENTS.md`.
