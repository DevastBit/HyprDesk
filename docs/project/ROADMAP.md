# Roadmap

## Phase 0 — GPUI Kit migration (active gate)

- [x] Phase 0 regression fixes: typed Bluetooth action data, symlink-safe config writes, post-reload configerrors rollback, Lua-compatible runtime dispatch, bounded provider command runner, dedicated persistent worker threads, and separate Wi-Fi scan/interface state.
- [x] Consolidate overlapping build and CI workflows into one strict verification workflow.
- [ ] Verify consolidated CI gates: fmt check, workspace check, tests, Clippy with warnings denied, optimized build, no-GTK source/linkage gate.
- [ ] Target Arch + Hyprland runtime acceptance and screenshot/RSS measurements (pending owner verification).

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

Feature development remains paused until the Phase 0 CI and owner-machine acceptance gates are complete. Do not claim runtime acceptance until CI and the owner's Arch + Hyprland checks pass.

## Phase 1 — Native Hyprland integration

- [x] Session/socket discovery and version query.
- [x] IPC adapter for monitor/workspace/client/active-window data.
- [x] Socket event-stream reader and event refresh policy.
- [x] Config discovery and guarded atomic replacement.
- [x] Backup, reload, IPC verification and rollback attempt.
- [x] Connect guarded config editor, diagnostics/preflight and read-only config inventories to GPUI views; advanced Lua-aware parsing/editing remains open.
- [ ] Add complete Lua/hyprlang parsing and validation.
- [ ] Add supported-version Hyprland integration tests.
- [ ] Harden metadata preservation and rollback reporting.

## Phase 2 — Control Center & macOS-inspired module catalog

Detailed checklist: [CONTROL_CENTER_APPEARANCE_TASKS.md](CONTROL_CENTER_APPEARANCE_TASKS.md)

- [ ] GPUI-only Control Center overview and module catalog, grouped like macOS Ventura Figure C.
- [ ] Wi-Fi tile and dedicated network settings panel inspired by UTokyo macOS Wi-Fi Step 1, with real NetworkManager state/actions and secure system fallback.
- [x] Bluetooth adapter state/power, paired-device connect/disconnect, known/discovered device inventory, and discovery start/stop through BlueZ with address validation.
- [ ] Dynamic device picker, pairing workflow, forget action, and stronger command/read-back verification across BlueZ versions.
- [x] Initial real Wi-Fi radio/scan/device status and radio enable/disable through NetworkManager, with Control Center refresh and read-back.
- [x] Real BlueZ adapter power/status/paired-device query and power controls in Control Center.
- [x] Core API for validated BlueZ paired-device connect/disconnect, with hardware-address validation and argv-safe command execution; Control Center per-device actions remain to be wired.
- [x] PipeWire default sink volume/mute query and controls in Control Center.
- [x] MPRIS Now Playing metadata/status and play-pause/next/previous controls in Control Center.
- [x] Saved NetworkManager profile inventory and first-profile activation/deactivation actions; activation uses NetworkManager's configured secret agent and reports provider errors.
- [ ] Credential-safe network editor, profile chooser, and complete Ethernet/VPN/Proxy/DNS controls.
- [ ] Focus/DND, Display, advanced Sound device routing, Battery policy and VPN integrations through detected Linux providers.
- [ ] Honest support map for AirDrop, Stage Manager, Screen Mirroring, True Tone, Siri, Time Machine and other Apple-only functions; Linux equivalents must be clearly named and backed by real capabilities.
- [ ] Other Modules: Accessibility Shortcuts, Hearing, Fast User Switching and Keyboard Brightness, with device/service capability detection.
- [x] Dedicated Network, Bluetooth, Sound and Display pages in the sidebar, in addition to the Control Center quick-control overview.
- [ ] Module search, category filters, visibility, order, pinning, persistence and unavailable states.
- [ ] Provider tests, error/permission/disconnect states and target Arch + Hyprland runtime acceptance.

## Phase 3 — Unified System / Noctalia / HyprDesk appearance

Detailed checklist: [CONTROL_CENTER_APPEARANCE_TASKS.md](CONTROL_CENTER_APPEARANCE_TASKS.md)

- [ ] System / Light / Dark appearance modes with backwards-compatible preference migration.
- [ ] Read system color scheme through XDG Desktop Portal when available, with verified optional fallbacks.
- [ ] HyprDesk follows system appearance at startup and updates live.
- [ ] GPUI semantic theme tokens cover all components and states.
- [ ] Verified Noctalia palette integration with opt-in, source indicators and deterministic precedence.
- [ ] Separate appearance-mode sync from exact palette sync; never assume Noctalia exports all colors.
- [ ] User accent/palette override, preview, validation and persistence.
- [ ] No silent system-wide theme mutation; no GTK reintroduction.
- [ ] Light/dark visual audit and tests for source failure, precedence and live updates.

## Later phases

- [ ] Theme Studio advanced palette editor.
- [x] Keybinds page reads current config path, inventories simple hyprlang bind directives, flags repeated key chords as possible conflicts and displays live `hyprctl configerrors` diagnostics; explicitly read-only and incomplete for Lua.
- [ ] Keybind Studio with Lua/hyprlang parser, conflict detection, preview and guarded apply/rollback.
- [x] Window Studio shows live Hyprland client class/title/workspace/address inventory and can focus or close the first listed client by validated address.
- [ ] Per-window action list, full window rules editor, preview and safe apply/rollback.
- [x] Workspace Studio has live workspace/monitor counts, ID/name/monitor/window inventory and direct switching controls for workspaces 1–5.
- [ ] Workspace creation, dynamic workspace actions, Layout Studio and HyprDesk Workspace Focus presets.
- [ ] Animation Studio and Input Studio.
- [ ] XDG App Launcher.
- [ ] Activity Center and resource monitoring.
  - [x] Core procfs/sysfs readers for real RAM/Swap, aggregate CPU counters, uptime, battery/UPS and bounded process inventory.
  - [x] CPU delta math and live procfs/process-bound tests.
  - [x] CPU usage delta calculation rejects zero/regressing samples rather than reporting fabricated percentages.
  - [x] Background 1-second polling and GPUI Activity Center cards for CPU load, RAM, swap, uptime, battery/UPS; top 8 resident processes sampled every 5 seconds (CI and live desktop validation pending).
  - [x] Add AMD DRM sysfs GPU busy percentage, VRAM used/total and hwmon temperature telemetry with unsupported metrics explicitly absent; Activity Center displays the available snapshot.
- [ ] Add interactive sortable process table, multi-vendor GPU providers, sensor labels (edge/hotspot/memory junction/fan) and target hardware validation.
  - [ ] Verify build, unit tests and runtime behavior on Arch + Hyprland.
- [ ] Profiles, backups and restore UI.
