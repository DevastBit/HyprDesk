# Building HyprDesk on Arch Linux

## Required packages

Install the native GTK4 development library, Rust/Cargo, the C/C++ build toolchain,
and pkg-config:

```bash
bash ./scripts/install-arch-deps.sh
```

The script uses pacman and asks sudo to install the packages.

## Compile

From the repository root:

```bash
bash ./build.sh
```

The optimized executable is written to:

```text
target/release/hyprdesk
```

Alternative commands:

```bash
cargo check
cargo build
cargo build --release
make build
```

## Run

```bash
bash ./scripts/run.sh
```

Or run the release binary directly:

```bash
./target/release/hyprdesk
```

## GTK version

Check the system GTK4 version with:

```bash
pkg-config --modversion gtk4
```

The Rust gtk4 crate is configured with the `v4_20` API feature, so the build expects
GTK 4.20 or newer development files. If your distribution ships an older GTK4,
remove or lower that Cargo feature only after verifying that the source does not use
newer APIs.

## Troubleshooting

- `pkg-config: gtk4 not found`: install the `gtk4` and `pkgconf` Arch packages.
- `cargo: command not found`: install the `rust` package.
- Linker/compiler errors: install `base-devel`.
- Build errors in Rust source are code issues; capture the complete output from
  `cargo build --release` before diagnosing them.

## Desktop launcher

After building, install the desktop entry locally:

```bash
mkdir -p ~/.local/share/applications
cp hyprdesk.desktop ~/.local/share/applications/
```

The launcher expects the executable to be on PATH. For a local installation:

```bash
mkdir -p ~/.local/bin
install -Dm755 target/release/hyprdesk ~/.local/bin/hyprdesk
```

Ensure `~/.local/bin` is included in PATH before launching from the application menu.
