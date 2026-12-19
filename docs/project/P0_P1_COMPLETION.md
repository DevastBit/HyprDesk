# P0 / P1 Completion Status and Remaining Acceptance Work

Status reviewed against current main source. Source implementation is not considered complete until CI and target Arch/Hyprland runtime verify it.

## P0 — UI foundation

| Item | Status | Acceptance criteria / remaining work |
|---|---|---|
| GTK4 shell, navigation and Home composition | Implemented in source | CI compile and visual runtime review |
| Embedded Fluid Glass CSS and dark/light switch | Implemented in source | Verify GTK warnings, persistence and contrast on target |
| Exact reference-image match | Blocked | Add approved screenshot to docs/design/reference/; compare and tune |
| Arch Linux build/run | Unverified | Build and launch on target Arch + GTK4; capture logs and screenshot |
| Scale/responsive behavior | Not verified | Test fractional scaling, small window, large window and multi-monitor |
| RAM/startup footprint | Not measured | Record idle RAM, startup time and avoid unnecessary polling |

P0 cannot be called fully complete while reference image and target runtime verification are outstanding.

## P1 — Live Hyprland data and safe config core

### Source work present
- Session/socket discovery and Hyprland version query.
- IPC JSON adapters for monitors, workspaces, clients and active window.
- socket2 event-stream reader.
- Standalone diagnostic CLI.
- Home page background query for monitor/workspace/window counts.\n- Home live state now consumes socket2 events and refreshes monitor/workspace/window snapshots on workspace, focus, window, monitor and config-reload events.\n- Event reader runs outside GTK, reports connection/error state, and retries after disconnects.\n- Typed event parsing and refresh-selection policy have unit tests.
- Config discovery supports current hyprland.lua first and legacy hyprland.conf second.
- Config write path checks concurrent content changes, creates timestamped backup, writes unique temporary file, syncs it, preserves existing permissions and atomically renames.
- Apply pipeline reports rollback/rollback-reload failures instead of silently ignoring them.

### Still required before P1 acceptance
1. Run cargo fmt --check, cargo check --workspace, cargo test --workspace and cargo clippy --workspace -- -D warnings; fix all errors.
2. Verify Home live-data integration builds and displays real counts without blocking GTK; test no-session and IPC-error paths.
3. Connect socket2 events to refresh strategy and update Home on relevant events; add reconnection and cancellation behavior.
4. Add Config Studio UI: read, edit, Preview, Diff, explicit confirmation, apply and status reporting.
5. Add proper validation for selected config format (Lua or legacy hyprlang) before writing. hyprctl configerrors reports compositor-loaded config errors; it is not a parser for arbitrary unsaved text.
6. Improve transaction durability: ownership/ACL/xattrs where required, race between snapshot and backup, cleanup failures, restore errors and visible rollback status.
7. Add unit tests using temporary files for backup, permission preservation, concurrent edits, NUL rejection, atomic replacement and rollback.
8. Add Hyprland integration tests for reload, configerrors output, IPC reconnection and event stream on supported versions.
9. Review config selection for split/include files and custom --config launch arguments; show detected active config rather than assuming only standard path.
10. Verify CI result and perform real Arch/Hyprland runtime smoke test before marking P1 done.

## Suggested execution order
- P0 runtime build and visual smoke test.
- P1 compile/test repair and Home IPC verification.
- P1 event refresh and error/reconnect behavior.
- P1 Config Studio preview/diff and explicit apply workflow.
- P1 validation + transaction hardening + tests.
- P1 CI and target Arch acceptance run.

## Honest delivery rule
No item is marked Done solely because code or documentation exists. Mark complete only after acceptance criteria pass and test evidence is recorded.