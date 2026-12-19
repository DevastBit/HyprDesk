# Hyprland Core — Preserved During UI Migration

## Implemented in hyprdesk-core

- Discover the current Hyprland session from `HYPRLAND_INSTANCE_SIGNATURE` and `XDG_RUNTIME_DIR/hypr/<signature>`.
- Validate the IPC socket and expose a version query.
- Query monitor, workspace, client and active-window JSON through `hyprctl`.
- Open `.socket2.sock` and parse compositor event lines.
- Discover Hyprland configuration candidates for current Lua and legacy hyprlang.
- Apply basic UTF-8/NUL validation, timestamped backup, temporary-file write, permission preservation and atomic rename.
- Reload Hyprland, verify IPC availability and attempt rollback on failure.
- Expose the diagnostics binary: `cargo run -p hyprdesk-core --bin hyprdesk-core-check`.

## Boundaries

The core crate is retained separately from the GPUI application. The current GPUI view consumes monitor, workspace and client counts through a background refresh task. Full configuration editing and diagnostics views remain future work.

## Limitations

- Basic validation is not a complete Lua/hyprlang parser or semantic validator.
- Backup, metadata preservation, permissions and rollback still require additional transaction hardening and tests.
- Hyprland command availability and output vary by version; target-version integration tests are required.
- The existing socket event stream remains available in the core API but is not yet wired to the GPUI view's refresh loop.
