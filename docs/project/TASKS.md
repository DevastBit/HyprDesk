# Task Board

Update this file whenever implementation changes.

## P0 — Blockers and foundations
- [ ] T001: Add owner's authoritative Home screenshot to `design/reference/home-reference.png`
- [ ] T002: Create Rust workspace and GTK4 executable
- [ ] T003: Set up CI (fmt, clippy, tests)
- [ ] T004: Establish token files and GTK CSS for light/dark themes
- [ ] T005: Implement reference-based Home layout skeleton

## P1 — Core live data and safety
- [ ] T010: Hyprland capability/version detection
- [ ] T011: Hyprland IPC adapter for monitors, workspaces, clients, active window
- [ ] T012: Config discovery and parser
- [ ] T013: Atomic safe-write + timestamped backup
- [ ] T014: Validation, reload, verification, rollback pipeline
- [ ] T015: Diagnostics and graceful unavailable states

## P2 — Feature modules
- [ ] T020: Theme Studio with palette import/export and safe apply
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

## P3 — Polish
- [ ] T040: Screenshot comparison against reference
- [ ] T041: Accessibility and keyboard navigation
- [ ] T042: Performance and idle-memory profiling
- [ ] T043: Packaging and installation docs

## Definition of done
Build succeeds; relevant tests pass; control works against a real system or shows a reasoned unavailable state; docs/task status updated; no unsupported claims.
