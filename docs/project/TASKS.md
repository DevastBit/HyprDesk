# Task Board

## P0 — UI foundation
- [x] T001: Create product and AI engineering docs
- [x] T002: Inspect FluidWin upstream and document GTK4 adaptation
- [x] T003: Add Rust + GTK4 application shell
- [x] T004: Implement Fluid Glass styling and Home composition
- [ ] T005: Add owner's exact Home screenshot to design/reference and match pixel layout (blocked: image asset not present in repository)
- [x] T006: Embed CSS using GResource and implement persistent dark/light theme switching
- [x] T007a: Use GTK4 display-level CSS provider API
- [x] T007b: Remove runtime working-directory dependency for stylesheet
- [x] T007c: Keep GTK CSS declarations supported by GTK4
- [ ] T007: Build/run on Arch and inspect runtime CSS warnings (not verifiable from remote GitHub editing)

## P1 — Live data and safe core
- [x] T010: Hyprland session/socket discovery and version query (core API + diagnostics CLI; build validation pending)
- [x] T011: Hyprland IPC read adapter for monitors, workspaces, clients, active window + socket2 event stream (GTK hookup pending)
- [x] T012: Config discovery, safe UTF-8/NUL guard and hyprctl config diagnostics (full Lua parser/semantic validator pending)
- [x] T013: timestamped backup + temporary-file atomic replacement
- [x] T014: guarded apply/reload/IPC verify/rollback core pipeline (GUI editor integration pending)
- [x] T015: standalone diagnostics CLI and explicit unavailable-session errors (GUI diagnostics panel hookup pending)

## P2 — Feature modules
- [ ] T020: Theme Studio and palette import/export
- [ ] T021: Keybind Studio and conflict detection
- [ ] T022: Window rules editor
- [ ] T023: Workspace Studio
- [ ] T024: Layout and Animation Studio
- [ ] T025: Input Studio
- [ ] T026: XDG App Launcher
- [ ] T027: Audio/microphone controls
- [ ] T028: NetworkManager controls
- [ ] T029: BlueZ Bluetooth controls
- [ ] T030: Profiles, backups, restore, diff

## Definition of done
Build and tests pass; controls are real or explicitly unavailable; docs reflect verified status.
