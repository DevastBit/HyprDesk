# Roadmap

## Phase 0 — GPUI Kit migration (active gate)

- [x] GPUI Kit 1.x application entry point and native window.
- [x] GPUI Kit Sidebar navigation and custom title bar.
- [x] Light/dark appearance through the built-in theme system.
- [x] Persistent theme preference.
- [x] Socket2-driven Hyprland IPC snapshot updates, relevant-event filtering and reconnect status.
- [x] Remove former UI source, stylesheets, resource files and build hooks.
- [x] Update CI, Arch setup, build scripts and documentation.
- [ ] Build, tests and Clippy pass on CI.
- [ ] Build and launch on the owner's Arch + Hyprland desktop.
- [ ] Verify navigation, theme persistence, socket event updates, reconnect and shutdown.
- [ ] Validate scaling, layout, keyboard focus and accessibility.
- [ ] Compare with the owner's exact Home reference image.
- [ ] Measure RAM, startup time and GPU usage.
- [ ] Evaluate Wayland Layer Shell behavior after normal window stability.

Feature development remains paused until Phase 0 acceptance is complete.

## Phase 1 — Native Hyprland integration

- [x] Session/socket discovery and version query.
- [x] IPC adapter for monitor/workspace/client/active-window data.
- [x] Socket event-stream reader and event refresh policy.
- [x] Config discovery and guarded atomic replacement.
- [x] Backup, reload, IPC verification and rollback attempt.
- [ ] Connect config diagnostics and editing workflows to GPUI views.
- [ ] Add complete Lua/hyprlang parsing and validation.
- [ ] Add supported-version Hyprland integration tests.
- [ ] Harden metadata preservation and rollback reporting.

## Later phases

After migration acceptance: Theme Studio, Keybind Studio, Window Studio, Workspace Studio, Layout/Animation Studio, Input Studio, XDG App Launcher and optional system-control adapters.
