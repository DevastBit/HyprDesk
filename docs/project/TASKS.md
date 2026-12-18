# Task Board

## P0 — UI foundation
- [x] T001: Create product and AI engineering docs
- [x] T002: Inspect FluidWin upstream and document GTK4 adaptation
- [x] T003: Add initial Rust + GTK4 application shell
- [x] T004: Implement initial Fluid Glass GTK CSS and Home cards
- [ ] T005: Add owner's Home screenshot to design/reference and match layout precisely
- [ ] T006: Embed CSS using GResource and implement robust theme switching
- [x] T007a: Replace deprecated StyleContext provider API with GTK4 free function\n- [x] T007b: Resolve CSS asset from Cargo manifest path instead of process working directory\n- [x] T007c: Remove unsupported GTK CSS text-align property\n- [ ] T007: Build and run on Arch Linux; inspect remaining runtime CSS and warnings

## P1 — Live data and safe core
- [ ] T010: Hyprland capability/version detection
- [ ] T011: Hyprland IPC adapter for monitors, workspaces, clients, active window
- [ ] T012: Config discovery/parser and validation
- [ ] T013: Atomic safe-write + timestamped backup
- [ ] T014: Apply/reload/verify/rollback pipeline
- [ ] T015: Diagnostics and graceful unavailable states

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
