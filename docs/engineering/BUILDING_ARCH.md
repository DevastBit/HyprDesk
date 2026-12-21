# Building HyprDesk on Arch Linux

## Required packages

GPUI's Linux backends require a C toolchain, Fontconfig, Wayland/X11 development libraries and a graphics loader:

```bash
sudo pacman -S --needed base-devel rust pkgconf fontconfig wayland libxkbcommon libxcb libxkbcommon-x11 vulkan-icd-loader
```

Rust **1.100 or newer** is required by the current locked GPUI Kit dependency graph; both application and core Cargo manifests declare this MSRV.
Verify the active toolchain:

```bash
rustc --version
cargo --version
```

## Check, build and run

From the repository root:

```bash
cargo fmt --all -- --check
cargo check --workspace --locked
cargo test --workspace --locked
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo build --release --workspace --locked
```

Run the optimized application (the script rebuilds the current checkout first):

```bash
bash ./scripts/run.sh
```

Or launch it directly:

```bash
./target/release/hyprdesk
```

## Runtime requirements

- Launch from a graphical Wayland or X11 session.
- A compatible graphics adapter and system driver must be available.
- GPUI selects the Wayland backend when `WAYLAND_DISPLAY` is set and retains X11 support.
- Native file dialogs require `xdg-desktop-portal` and a suitable file chooser backend; the base application window does not.

## Desktop launcher

```bash
mkdir -p ~/.local/bin ~/.local/share/applications
bash ./setup.sh
```

Ensure `~/.local/bin` is included in PATH before launching from the application menu.
