# Engineering Report

## Current status

- Phase 0 foundation audit is in progress on `main`.
- Source changes are implemented; compile/test/Clippy/release evidence is **pending CI** unless a workflow result is linked below.
- Arch + Hyprland + Noctalia runtime and visual acceptance are **pending owner verification**.
- The full-resolution Home reference is checked in at `docs/design/reference/home-reference.webp` (plus a 1440×900 derivative); pixel-level parity still requires a target runtime screenshot and comparison.

## Verified code-level fixes in this batch

| Area | Change | Evidence |
|---|---|---|
| Bluetooth UI → provider | Typed device inventory (address/name/paired/connected/trusted); row actions pass MAC directly; placeholder/unpaired connect disabled | Regression tests added; CI pending |
| Bluetooth discovery | 8-second process startup bound with cleanup on timeout | CI/runtime pending |
| Config write safety | Canonical target path preserves dotfile symlink while keeping backup + atomic replacement | Symlink regression test added; CI pending |
| Config apply | Post-reload configerrors validation and IPC check; rollback on failed validation | CI/runtime pending |
| Lua Hyprland | Workspace/focus/close dispatch uses documented Lua dispatch syntax; runtime layout/allowlisted booleans use eval + hl.config | Current Hyprland docs checked; tests added; runtime pending |
| Network UI state | Scan result list remains distinct from NetworkManager interface state after connect/disconnect | Code review; CI pending |
| GPUI executor | Long-lived event and telemetry loops moved to dedicated threads; channel receiver tasks remain on GPUI | Code review; CI/runtime pending |
| Window Rules | Active-config rule inventory with line numbers and guarded Config Studio handoff | Parser tests added; CI pending |

## Additional foundation hardening

- A shared provider command runner now bounds process lifetime, kills timed-out children and drains stdout/stderr concurrently to avoid pipe deadlock.
- NetworkManager, PipeWire, BlueZ, MPRIS, brightnessctl, Hyprland CLI, configerrors/reload, root disk query and Home update/firewall/date probes use explicit timeouts.\n- Wi-Fi radio, backlight percentage, PipeWire sink volume/mute, capture-source mute, Noctalia theme/DND, BlueZ adapter/device actions and Hyprland runtime options now verify authoritative read-back; read-back mismatches are surfaced as provider errors.
- Bluetooth discovery/connect/pair/forget are bounded; per-device info is queried only for paired devices, while discovered rows remain present when optional info lookup fails.
- CI workflows were consolidated into one workflow with formatting check, locked workspace check/test, strict Clippy, release build and no-GTK source/linkage gate.
- Rust 1.100 MSRV is declared in both Cargo manifests, matching the current GPUI Kit dependency documentation; the rolling Arch CI toolchain is expected to meet it but has not yet run this revision.

These are source-level changes; the actual CI result and target-system behavior remain pending verification.

## Feature matrix

| Module | Provider / behavior | Status |
|---|---|---|
| Hyprland IPC | Socket2, live monitor/workspace/client snapshots | Implemented; runtime pending |
| Config Studio | backup, validate, apply, reload, IPC/configerrors verification, rollback | Implemented; runtime pending |
| Home | live telemetry, quick controls, workspace and status cards | Implemented; reference visual acceptance pending |
| Control Center | NetworkManager, BlueZ, PipeWire, brightness, DND and MPRIS actions | Partial; full catalog/layout customization open |
| Bluetooth | BlueZ inventory and adapter/device actions | Structured action path fixed; provider edge cases pending |
| Network | NetworkManager scan/radio/saved profile connect/disconnect | Partial; credential-safe new/hidden/enterprise connection and advanced settings open |
| Audio | PipeWire sink/source, volume/mute and device inventory | Partial; per-app streams/profile/balance/mic gain/test audio open |
| Display | monitor inventory, backlight and DND controls | Partial; mode/scale/rotation/arrangement/mirror/night-light controls open |
| Window Studio | live client inventory, focus and close | Partial; full window-rule editor and previews open |
| Keybind Studio | hyprlang inventory and duplicate chord warnings | Partial; Lua-aware parser/editor and guarded conflict-aware apply open |
| Workspace Studio | live workspace inventory and switching | Partial; create/dynamic actions and focus presets open |
| Activity Center | process inventory and telemetry | Partial; per-core charts, GPU vendor coverage and confirmed terminate actions open |
| Theme Studio | reference semantic theme, Light/Dark and existing theme controls | Partial; system/XDG portal sync and complete palette ecosystem open |
| App Launcher | desktop entry search/category/favorites and GIO launch | Implemented; runtime acceptance pending |
| Profiles / Backups | owned snapshots, backups and guarded restore/apply | Implemented; runtime acceptance pending |

## Acceptance gates

- [ ] `cargo fmt --all -- --check`
- [ ] `cargo check --workspace --locked`
- [ ] `cargo test --workspace --locked`
- [ ] `cargo clippy --workspace --all-targets --locked -- -D warnings`
- [ ] `cargo build --release --workspace --locked`
- [ ] `scripts/verify-no-gtk.sh`
- [ ] Arch + Hyprland runtime smoke tests (pending owner verification)
- [ ] 1440×900 and narrow-window screenshot comparison against the full-resolution reference (pending owner verification)
- [ ] Idle RSS/CPU/startup measurements on target machine (pending owner verification)
