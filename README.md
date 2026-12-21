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

Rust **1.100 or newer** is required by the current locked GPUI Kit dependency graph. Check the active toolchain:
Check the active toolchain:

```bash
rustc --version
cargo --version
```

Build and run without installing system packages:

```bash
cargo build --release --workspace --locked
./target/release/hyprdesk
```

To update the application-menu and dock launcher to this checkout:

```bash
bash ./setup.sh
```

This installs only a small user-level launcher in `~/.local/bin` and a desktop entry in `~/.local/share/applications`. The launcher rebuilds from this checkout before starting, so it cannot silently keep running a copied old binary. It does not install system packages.

## Verify

Confirm the resolved dependencies and built executable contain no GTK-family libraries:

```bash
bash ./scripts/verify-no-gtk.sh
```

```bash
cargo fmt --all -- --check
cargo check --workspace --locked
cargo test --workspace --locked
cargo clippy --workspace --all-targets --locked -- -D warnings
```

A graphical Wayland or X11 session and a working graphics driver are required to open the application window.

## Project status

- GPUI Kit migration and current provider work remain subject to CI and target Arch/Hyprland runtime verification.
- Activity Center currently reads real procfs/sysfs CPU, RAM, swap, uptime, battery and top-process data in a background sampler.\n- Control Center currently has real optional NetworkManager Wi-Fi radio/scan/device status and enable/disable, BlueZ adapter/pairing/power, PipeWire default sink volume/mute, MPRIS transport/metadata, and brightnessctl backlight actions.\n- Settings currently includes allowlisted Hyprland runtime animation/blur/shadow toggles, Noctalia theme mode/DND IPC, and timedatectl NTP status/actions.\n- Provider utilities (nmcli, bluetoothctl, wpctl, playerctl, brightnessctl, noctalia, timedatectl) are optional runtime-detected integrations; HyprDesk does not install them or pretend they exist.
- [Task board](docs/project/TASKS.md)
- [Roadmap](docs/project/ROADMAP.md)
- [Architecture](docs/engineering/ARCHITECTURE.md)
- [Build instructions](docs/engineering/BUILDING_ARCH.md)

## Principles

- Hyprland + Noctalia first; do not replace the existing shell.
- Real system state only; no fake metrics or controls.
- Safe configuration edits require backup, validation, apply, reload, verification and rollback.
- Keep code and docs in English.
