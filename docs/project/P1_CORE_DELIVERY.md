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

The core crate is retained separately from the GPUI application. The GPUI view consumes socket2 events through a background worker, refreshes monitor/workspace/client counts only for relevant events, and retries the socket connection after failures. Full configuration editing and diagnostics views remain future work.

## Limitations

- Basic validation is not a complete Lua/hyprlang parser or semantic validator.
- Backup, metadata preservation, permissions and rollback still require additional transaction hardening and tests.
- Hyprland command availability and output vary by version; target-version integration tests are required.
- The event stream is wired to the GPUI view. The background reader is retained by a GPUI task; explicit interruption of a blocking socket read at application shutdown remains an acceptance item.
