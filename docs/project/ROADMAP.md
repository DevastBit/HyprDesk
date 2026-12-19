# Roadmap

## Phase 0 — UI foundation
- [x] GTK4 application shell and sidebar navigation
- [x] Home overview composition and Fluid Glass visual system
- [x] Dark/light CSS theme switch
- [x] Persist selected theme in user config
- [x] Embed CSS resources for launch-from-anywhere behavior
- [ ] Pixel-match approved Home reference (reference image unavailable in repo)
- [ ] Build and run on target Arch/Hyprland system
- [ ] Verify responsive layout, GTK warnings, RAM and startup footprint

## Phase 1 — Native Hyprland integration (partial implementation)
- [x] Session/socket discovery and version query
- [x] IPC adapter for monitor/workspace/client/active-window data
- [x] socket2 event-stream reader
- [x] Config discovery (Lua default + legacy hyprlang)
- [x] Basic backup, atomic replace, permission preservation and concurrent-edit guard
- [x] Initial reload/verify/rollback pipeline with surfaced rollback errors
- [x] Home background query for monitor/workspace/window counts
- [x] Standalone diagnostics CLI
- [ ] Build, test and Clippy pass for full workspace
- [ ] Verify live Home data on target session and handle no-session/errors
- [ ] Event-driven UI refresh, reconnect and cancellation
- [ ] Config Studio editor, Preview, Diff and confirmation
- [ ] Format-aware validation of unsaved Lua/hyprlang config
- [ ] Harden transaction against races, permissions/metadata loss and failed rollback
- [ ] Unit and supported-version Hyprland integration tests
- [ ] Arch/Hyprland runtime acceptance and evidence

## Phase 2 — Studios
- [ ] Theme Studio palette import/export
- [ ] Keybind and Window Studio
- [ ] Workspace, Layout, Animation and Input Studio

## Phase 3 — System controls
- [ ] XDG App Launcher
- [ ] Audio/microphone adapter
- [ ] NetworkManager and BlueZ adapters
- [ ] Optional display/power controls

## Phase 4 — Quality and release
- [ ] UI/reference comparison and accessibility review
- [ ] Integration tests on supported Hyprland versions
- [ ] Packaging, install/uninstall and user documentation
- [ ] Release checklist and known-limitations page

See [P0/P1 completion status and acceptance work](P0_P1_COMPLETION.md).
