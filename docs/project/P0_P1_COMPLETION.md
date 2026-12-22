# UI Migration and Core Acceptance Status

## GPUI Kit migration

| Item | Source status | Acceptance |
|---|---|---|
| GPUI Kit 1.x dependency and official backend | Implemented | CI build required |
| Native window, title bar and navigation | Implemented | Runtime interaction test required |
| Light/dark appearance and persisted choice | Implemented | Verify on target desktop |
| socket2 event-driven Hyprland snapshot refresh | Implemented | Verify no-session, event filtering and reconnect behavior |
| Former UI dependencies and assets removed | Implemented in source tree | Run repository-wide residual scan |
| Arch setup, launcher, build scripts and CI updated | Implemented | Run CI and target build |
| Owner reference-image comparison | Reference assets present (`docs/design/reference/home-reference.webp`, `home-reference-1440.webp`) | Visual comparison still requires rendering the GPUI app on target desktop |
| RAM/startup/GPU measurement | Not measured | Record on target machine |

## Core source work present

- Hyprland session discovery and version query.
- JSON adapters for monitors, workspaces, clients and active window.
- socket2 event parsing and refresh-selection policy.
- Standalone diagnostic CLI.
- Config discovery, UTF-8/NUL checks, timestamped backups, atomic temporary-file replacement and concurrent-edit checks.
- Guarded apply/reload/IPC verification and rollback attempt.

## Remaining acceptance work

1. Run `cargo fmt --all -- --check`, `cargo check --workspace`, `cargo test --workspace` and `cargo clippy --workspace --all-targets -- -D warnings`.
2. Build and launch on the target Arch installation with a current stable Rust toolchain compatible with the locked dependency graph.
3. Verify GPUI window creation, Sidebar navigation, theme persistence and background IPC updates.
4. Test no-session and partial IPC failures, relevant and irrelevant socket events, and two-second reconnect behavior.
5. Test fractional scaling, keyboard focus, accessibility and multiple monitors.
6. Compare Home composition with the owner's reference screenshot once it is available.
7. Measure startup time, idle RAM and GPU use before resuming feature work.

## Acceptance rule

Do not mark the migration complete based on a source-only commit. CI and target-desktop evidence are required.
