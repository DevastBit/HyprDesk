# HyprDesk

A lightweight Rust + GPUI Kit desktop companion and configuration studio for Hyprland. It is designed to coexist with Noctalia, which remains responsible for the shell, panel and dock.

## Application stack

- GPUI Kit 1.x for the native application UI, reusable components and themes.
- GPUI for the GPU-rendered desktop window and event loop.
- `hyprdesk-core` for Hyprland IPC, event parsing, configuration safety and diagnostics.
- Native Wayland and X11 backends; Wayland is the primary target on Hyprland.

The application UI uses GPUI Kit exclusively.

## Build on Arch Linux

Install the native toolchain and GPUI platform libraries:

```bash
sudo pacman -S --needed base-devel rust pkgconf fontconfig wayland libxkbcommon libxcb libxkbcommon-x11 vulkan-icd-loader
```

Use a current stable Rust toolchain compatible with the resolved GPUI dependency set.
Check the active toolchain:

```bash
rustc --version
cargo --version
```

Build and run:

```bash
cargo build --release --workspace
cargo run --release
```

Or use the project scripts:

```bash
bash ./scripts/install-arch-deps.sh
bash ./build.sh
bash ./scripts/run.sh
```

## Verify

```bash
cargo fmt --all -- --check
cargo check --workspace
cargo test --workspace
cargo clippy --workspace --all-targets -- -D warnings
```

A graphical Wayland or X11 session and a working graphics driver are required to open the application window.

## Project status

- GPUI Kit migration: source migration in progress until CI and target Arch/Hyprland runtime verification pass.
- [Task board](docs/project/TASKS.md)
- [Roadmap](docs/project/ROADMAP.md)
- [Architecture](docs/engineering/ARCHITECTURE.md)
- [Build instructions](docs/engineering/BUILDING_ARCH.md)

## Principles

- Hyprland + Noctalia first; do not replace the existing shell.
- Real system state only; no fake metrics or controls.
- Safe configuration edits require backup, validation, apply, reload, verification and rollback.
- Keep code and docs in English.
