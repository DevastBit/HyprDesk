# GPUI Kit Application Implementation

## Framework

- GPUI Kit 1.x is the only application UI toolkit.
- GTK, GTK4, GLib, GDK, GObject, GIO and GTK-based webview layers are not application dependencies.
- GPUI provides the native window, renderer, event loop and input infrastructure through its Wayland/X11 platform crates.
- GPUI Kit provides the component system, semantic theme registry, reusable controls, navigation and overlay root.
- The application uses the official GPUI backend selected by GPUI Kit 1.0.

Upstream:
- GPUI Kit: https://github.com/longbridge/gpui-kit
- Getting started: https://gpui-kit.com/docs/getting-started/
- Linux platform: https://gpui.rs/docs/platforms/linux/

## UI composition

- A GPUI Kit `Sidebar` provides navigation.
- The application uses a custom in-window header and requests a client-decorated window without the previous title bar.
- GPUI Kit's semantic theme system controls light and dark appearance.
- Views use GPUI layout primitives and theme tokens for cards, metrics and status.
- The Hyprland socket2 reader and IPC snapshot refresh run on the GPUI background executor. Relevant compositor events update a channel-backed snapshot; only the view entity is updated on the foreground executor. Connection failures retry after two seconds.
- The selected appearance is saved under `$XDG_CONFIG_HOME/hyprdesk/theme` or `~/.config/hyprdesk/theme`.

## Platform and packaging

The application targets Wayland first on Hyprland and retains X11 support. A compatible graphics driver is required. Native file dialogs can be integrated through the system portal when a feature needs them.

## Migration acceptance

- No previous UI toolkit dependencies, source files, CSS resources or resource compiler hooks remain in the current source tree.
- The resolved Cargo dependency graph contains no GTK/GLib/GDK/GObject/GIO crates.
- The application builds and tests using the documented Arch dependency set.
- CI passes formatting, check, tests, Clippy and the release build.
- Runtime smoke testing verifies window creation, navigation, theme persistence, event-driven IPC refresh, reconnect behavior and clean application shutdown on Arch + Hyprland.
- Memory, startup time, scaling and the owner's reference composition are reviewed before the migration is declared fully accepted.
