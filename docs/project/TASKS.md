# Task Board

## Migration gate — GPUI Kit only

- [x] M001: Replace the application UI dependency with GPUI Kit 1.x.
- [x] M002: Rebuild startup, native window creation, navigation and title bar with GPUI.
- [x] M003: Replace app styling with GPUI Kit semantic themes and native style primitives.
- [x] M004: Connect the Hyprland socket2 event stream to the GPUI background executor and foreground view.
- [x] M005: Remove former UI source, stylesheet files, resource manifest and resource build script.
- [x] M006: Remove former UI libraries and build-time dependencies from Cargo and Arch scripts.
- [x] M007: Update CI, launcher metadata, build scripts and project documentation.
- [ ] M008: Confirm the current Arch stable Rust toolchain builds GPUI Kit on the target installation.
- [ ] M009: Pass CI formatting, workspace check, tests, Clippy and optimized build.
- [ ] M010: Runtime smoke test on Hyprland Wayland: startup, navigation, theme persistence, socket2 event refresh, reconnect behavior and clean shutdown.
- [ ] M011: Verify fractional scaling, resizing, keyboard focus and accessibility.
- [ ] M012: Compare Home layout to the owner-provided reference image.
- [ ] M013: Measure idle RAM, startup time and GPU use on the target machine.
- [ ] M014: Evaluate Wayland Layer Shell behavior only after normal GPUI window stability is verified.

## Feature development paused

No new feature modules are to be started until M008–M013 pass. Existing core functionality remains isolated in `crates/hyprdesk-core`.

## Functional UI progress\n\n- [x] Add live Hyprland window inventory with individually validated focus/close actions for every listed client in Window Studio.\n- [x] Add monitor resolution/refresh/scale and workspace ID/name/monitor/window inventory to Workspace Studio.\n- [x] Add read-only hyprlang bind directive inventory with config path/status to Keybinds; Lua parsing and editing remain open.\n- [x] Add live workspace/monitor inventory and dynamic switch controls for every reported positive workspace ID (validated 1–99).\n- [x] Add saved NetworkManager profile list with per-profile activation/deactivation controls using argv-safe nmcli calls.\n- [x] Add BlueZ paired-device connect/disconnect for the first listed device and discovery on/off controls.\n- [x] Add PipeWire sink/source inventory, per-output default selection by validated numeric ID, and live volume/mute controls.\n- [x] Add AMD DRM GPU busy/VRAM and hwmon temperature snapshot to Activity Center, with missing sysfs metrics displayed as unavailable.\n- [x] Add dedicated Network, Bluetooth, Sound and Display pages to the sidebar, separate from the Control Center overview.
- [x] Add per-profile NetworkManager actions, per-device paired Bluetooth connect/disconnect, per-output PipeWire routing, per-window focus/close and live workspace switching.
- [ ] Complete module catalog customization, safe full config editor, Lua-aware keybind conflict detection and target runtime acceptance.\n\n## Preserved core work

- [x] Hyprland session and IPC discovery.
- [x] Monitor, workspace, client and active-window query methods.
- [x] Socket event parsing and refresh policy.
- [x] Config discovery, NUL guard, timestamped backup, atomic replacement and concurrent-edit guard.
- [x] Guarded apply, reload, IPC verification and rollback attempt.
- [ ] Connect configuration editing and diagnostics workflows to GPUI views.

## Definition of done

The migration is complete only after source-removal checks, CI gates and target Arch/Hyprland runtime checks pass. A source commit alone is not acceptance evidence.
