# Building HyprDesk on Arch Linux

## Required packages

GPUI's Linux backends require a C toolchain, Fontconfig, Wayland/X11 development libraries and a graphics loader:

```bash
sudo pacman -S --needed base-devel rust pkgconf fontconfig wayland libxkbcommon libxcb libxkbcommon-x11 vulkan-icd-loader
```

Use a current stable Rust toolchain compatible with the resolved dependency set. The upstream GPUI Kit manifest does not publish a specific `rust-version` value.
Verify the active toolchain:

```bash
rustc --version
cargo --version
```

## Check, build and run

From the repository root:

```bash
cargo fmt --all -- --check
cargo check --workspace
cargo test --workspace
cargo clippy --workspace --all-targets -- -D warnings
cargo build --release --workspace
```

Run the optimized application:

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
install -Dm755 target/release/hyprdesk ~/.local/bin/hyprdesk
install -Dm644 hyprdesk.desktop ~/.local/share/applications/hyprdesk.desktop
```

Ensure `~/.local/bin` is included in PATH before launching from the application menu.
