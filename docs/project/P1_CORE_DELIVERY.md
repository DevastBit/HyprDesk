# P1 Core Integration — implementation snapshot

## Implemented in hyprdesk-core
- Discover current Hyprland session using `HYPRLAND_INSTANCE_SIGNATURE` and `XDG_RUNTIME_DIR/hypr/<signature>`.
- Validate IPC socket presence and expose version query.
- Query JSON monitor, workspace, client and active-window data via hyprctl.
- Open `.socket2.sock` and read event lines.
- Find config under `$XDG_CONFIG_HOME/hypr/hyprland.conf` or `~/.config/hypr/hyprland.conf`.
- UTF-8/NUL basic guard; timestamped backup; write temp then rename.
- Apply, call `hyprctl reload`, verify IPC responds, and attempt rollback if reload or verification fails.
- Diagnostic binary `cargo run -p hyprdesk-core --bin hyprdesk-core-check`.

## Important safety and limitations
- The IPC and config APIs are in a new core crate; GTK pages are not yet connected to them.
- Config validation currently uses `hyprctl config errors` as a live compositor diagnostic plus basic text checks. It is not a complete parser or semantic validator for every Hyprland Lua/hyprlang config form.
- The apply function is an initial guarded pipeline, not a production transaction manager: backup restore can fail and must be surfaced; full file permissions/ownership preservation, concurrent-edit detection, structured reload result handling and robust rollback tests remain.
- `hyprctl config errors` availability/behavior varies by Hyprland release; target version integration tests are required.
- Remote source commits have not been compiled or exercised on the user's Arch + Hyprland machine. CI result pending.

## Next P1 work
1. Wire live data into GTK Home/status page and add async refresh/event handling.
2. Add config preview/diff editor with explicit confirmation before writes.
3. Add complete Lua/hyprlang parse/validation path appropriate to detected version.
4. Add robust apply transaction, permissions preservation, concurrent edit detection, rollback report and integration tests.
5. Run core diagnostics and build on target Arch/Hyprland; mark completion only after results.
