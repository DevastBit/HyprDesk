# GPUI Kit UI Foundation

## Source implementation

- Native GPUI application startup and window lifecycle.
- GPUI Kit Sidebar navigation for Home, Window Studio, Workspaces, Theme Studio, Keybinds and Settings.
- Custom title bar and main content layout.
- Light/dark modes through the GPUI Kit theme engine, with persistent user preference.
- Background Hyprland snapshot refresh for monitor, workspace and client counts.
- Explicit offline and unavailable states. No fabricated telemetry or fake controls.
- The existing Hyprland core remains outside the UI layer.

## Build dependencies

Arch Linux:

```sh
sudo pacman -S --needed base-devel rust pkgconf fontconfig wayland libxkbcommon libxcb libxkbcommon-x11 vulkan-icd-loader
cargo run
```

GPUI Kit 1.0 requires Rust 1.100 or newer. See [Arch build instructions](../engineering/BUILDING_ARCH.md).

## Acceptance status

The source migration is implemented. It is not accepted until CI passes and the application is launched on the target Arch + Hyprland desktop. Visual comparison, scaling, keyboard navigation, memory and startup measurements remain open.
