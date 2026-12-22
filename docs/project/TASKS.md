# Task Board

## Phase 0 foundation audit — main

- [x] Bluetooth UI extracts validated MAC addresses from rows; no display name is passed as the device selector.
- [x] Bluetooth core exposes structured address/name/paired/connected/trusted inventory and UI actions consume typed fields.
- [x] Bluetooth placeholder/unpaired rows do not expose enabled connect actions.
- [x] Preserve symlinked Hyprland config targets through atomic save and backup.
- [x] After config reload, verify Hyprland IPC and configerrors; invalid reloads trigger rollback.
- [x] Lua config workspace/focus/close dispatch uses documented Hyprland Lua dispatcher expressions; hyprlang dispatch remains supported.
- [x] Lua runtime layout and allowlisted bool settings use hyprctl eval + hl.config rather than deprecated keyword path.
- [x] Bound Bluetooth scan command startup and clean up timed-out process.
- [x] Keep Wi-Fi scan list and NetworkManager interface state in separate UI fields after profile activation/deactivation.
- [x] Add NetworkManager terse-output parser regressions for escaped SSID colons, empty fields, literal escaped backslashes and delimiter handling after the expected field count.
- [x] Extract Noctalia DND output parser and cover enabled/disabled aliases, whitespace trimming and invalid/empty provider responses.
- [x] Noctalia theme-mode and DND setters now reject successful commands whose authoritative read-back differs from the requested state (Auto mode is verified as a valid resolved mode).
- [x] Add unit coverage for Noctalia theme mode/palette validation and DND response parsing, including malformed values.
- [x] Extract brightness snapshot parsing and test percent math, zero maximum, out-of-range values and malformed numeric output.
- [x] Fix literal backslash-n output in Bluetooth/audio inventories and add multiline-render regression test.
- [x] Fix README literal `\\n` in project status and document the declared Rust 1.100 MSRV.
- [x] Move long-running compositor/system telemetry loops off GPUI's shared background executor.
- [x] Add shared timeout runner for NetworkManager, PipeWire, BlueZ, MPRIS, brightness, Hyprland IPC, config reload/validation, Noctalia, timedatectl and system probes.
- [x] Keep app-launch command in background and bound GIO desktop-entry launch to 10 seconds.
- [x] Consolidate duplicate GitHub Actions workflows; strict fmt check, tests, Clippy, release build and no-GTK gate are now configured in one workflow with a 45-minute job timeout.
- [x] Declare Rust 1.100 MSRV in both workspace application and core manifests based on GPUI Kit dependency requirements.
- [x] Verify default PipeWire sink volume and mute setters against live provider read-back; retain strict capture-source mute verification.\n- [x] Verify NetworkManager Wi-Fi radio changes and brightnessctl percentage changes against provider read-back (bounded rounding tolerance for backlight).\n- [x] Add MPRIS transport action allowlist regression coverage so arbitrary command strings are rejected before provider invocation.\n- [x] Verify allowlisted Hyprland runtime boolean toggles against the returned `getoption` boolean state instead of treating a successful dispatch as proof.\n- [ ] Audit every provider mutation for command timeout, state read-back, and rollback/error reporting (remaining cross-provider acceptance).
- [x] `cargo fmt --all -- --check` passes in CI for current formatted source.
- [x] `cargo check --workspace --locked` passes in CI for current main.
- [ ] Finish provider regression tests and pass CI test/Clippy/release build plus source-removal gate.
- [ ] Target Arch + Hyprland runtime acceptance — pending owner verification.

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

## Required modules — reference UI and full navigation

- [x] Control Center and standalone App Launcher entry points.
- [x] Theme Studio and Appearance Studio with persistent light/dark selection.
- [x] Window Manager Studio with live Hyprland client inventory and focus/close actions.
- [x] Keybind Manager, Workspace Manager, Layout Studio and Animation Studio navigation.
- [x] Window Rules Studio inventories rule directives from the active config with source line numbers and routes edits through guarded Config Studio.
- [x] Config Studio with source editor, validation, automatic backup, reload, IPC verification and rollback.
- [x] Input Devices Studio with live PipeWire input inventory and default microphone selection.
- [x] Audio Studio with PipeWire outputs/inputs, default selection, volume and mute.
- [x] Network Studio with NetworkManager radio, visible networks and saved profile actions.
- [x] Bluetooth Studio with BlueZ adapter/device actions.
- [x] Desktop Profiles, Backup & Restore, Diagnostics and Hyprland Integration Engine navigation.
- [ ] Complete pixel-level comparison against the supplied light/dark reference image and verify each module at runtime.

## Feature development paused

No new feature modules are to be started until M008–M013 pass. Existing core functionality remains isolated in `crates/hyprdesk-core`.

## Functional UI progress

- [x] Live Hyprland client inventory with individually validated focus and close actions for each listed window.
- [x] Live monitor/workspace summaries and dynamic workspace switching for every reported positive ID within the validated 1–99 range.
- [x] Read-only hyprlang bind inventory and Hyprland config diagnostics; Lua parsing/editor remains open.
- [x] NetworkManager scan/radio state and saved profile inventory with per-profile activate/disconnect actions using argv-safe calls.
- [x] BlueZ adapter power/discovery controls and per-device paired-device connect/disconnect actions.
- [x] Control Center lists discovered Bluetooth devices with validated pair actions via the BlueZ system agent and verifies pairing by reading back the paired-device inventory.
- [x] PipeWire sink/source inventory, live default volume/mute and per-output routing by validated numeric device ID.
- [x] Default PipeWire capture-source mute state and toggle are queried and verified by read-back, exposed in Home and Control Center.
- [x] Dedicated Network, Bluetooth, Sound and Display pages in addition to Control Center overview.
- [x] Activity Center process table (PID/name/RSS/state) with live procfs refresh and name/RSS sorting.
- [x] Home implements the redesigned dashboard (`src/home.rs`): system pulse, Wi-Fi/Bluetooth/Focus/Night light tiles, volume and brightness sliders, now playing, workspace miniatures, needs-attention list, power menu with two-step confirm and the full grouped sidebar with search; every value comes from a provider and unavailable sources are shown as unavailable. Night light state cannot be queried from Noctalia, so the tile only toggles.
- [x] Pages query their providers the first time they are opened (`HyprDesk::go_to`), so Control Center, Network, Bluetooth, Sound, Display, Layouts, Keybinds, Appearance and Settings never open on "Not queried yet".
- [x] Home can open the full Control Center and App Launcher as independent undecorated client-side windows while retaining in-main-window navigation.
- [x] Native App Launcher discovers visible user/system `.desktop` entries, supports live text search/category filters and a persistent favorites panel, and launches through GIO argv-safe execution with explicit errors.
- [x] Backup & Restore page creates timestamped user backups, discovers automatic/manual copies, and restores through the existing backup-before-write + Hyprland reload/IPC verification/rollback pipeline.
- [x] Profiles page saves named config snapshots, rejects unsafe/duplicate names, lists and deletes owned profiles, and applies with backup-before-write, reload, IPC verification and rollback.
- [x] Config Editor uses GPUI's source editor for the active Lua/hyprlang config and applies through backup-first reload, IPC verification and rollback.
- [x] Diagnostics page shows live compositor/system provider state, CLI availability, Noctalia/NetworkManager/BlueZ/PipeWire status and read-only config preflight.
- [x] About page displays the built package version, runtime stack, compositor status and configuration safety model.
- [x] Appearance page switches the app's persisted Light/Dark theme; Animation Studio exposes allowlisted runtime toggles for animations, blur, shadows and VFR with explicit temporary-state reporting.
- [x] Layout Studio reads the active Hyprland layout and switches between validated Master/Dwindle choices with IPC read-back verification; runtime-only persistence is clearly stated.
- [x] Control Center has continuous PipeWire volume and backlight sliders plus selectable scan results when a matching saved NetworkManager profile is available; no credential bypass or fake connect action.
- [x] AMD DRM GPU busy/VRAM and hwmon temperature snapshots; unsupported metrics remain explicitly unavailable.
- [ ] Full configurable module catalog, safe keybind/window-rule editor, Lua-aware conflict detection and target Arch/Hyprland runtime acceptance.

## Preserved core work

- [x] Hyprland session and IPC discovery.
- [x] Monitor, workspace, client and active-window query methods.
- [x] Socket event parsing and refresh policy.
- [x] Config discovery, NUL guard, timestamped backup, atomic replacement and concurrent-edit guard.
- [x] Guarded apply, reload, IPC verification and rollback attempt.
- [x] Connect guarded configuration editing, diagnostics/preflight and window-rule/keybind read-only inventories to GPUI views; advanced Lua-aware parsing and editing remain separate open tasks.

## Definition of done

The migration is complete only after source-removal checks, CI gates and target Arch/Hyprland runtime checks pass. A source commit alone is not acceptance evidence.
