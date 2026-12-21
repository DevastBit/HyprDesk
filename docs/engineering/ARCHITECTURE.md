# Architecture

## Stack
- Declared MSRV: Rust 1.100, based on the current GPUI Kit locked dependency graph; CI runs on the rolling Arch toolchain.
- Optional CLI providers use a shared argv-safe bounded runner with concurrent pipe draining and child cleanup on timeout.
- Rust workspace with a GPUI Kit 1.x desktop application.
- GPUI native rendering, window lifecycle, input and event loop.
- GPUI Kit components, semantic theme system and overlay root.
- Hyprland IPC/CLI and socket2 event-stream adapter isolated behind `hyprdesk-core`.
- Dedicated OS threads consume the long-lived Hyprland socket2 stream and sample system telemetry; bounded channel receiver tasks on GPUI update view entities. Blocking/infinite workers never occupy the shared GPUI background executor.
- Optional D-Bus/system adapters for PipeWire, NetworkManager, BlueZ and other services.
- Configuration parsing, validation, backups and safe apply/rollback in the core layer.

## Boundaries
- `src/main.rs`: GPUI Kit startup, navigation, view state and UI composition.
- `crates/hyprdesk-core`: domain logic, Hyprland IPC, socket events, config discovery, validation and safe writes.
- `scripts/`: Arch dependency installation and build/run helpers.
- `.github/workflows/`: formatting, compile, test, lint and release-build checks.

## Engineering constraints
- Keep the UI responsive; use GPUI background tasks for blocking system calls and socket reads, then update view entities on the foreground executor.
- Keep presentation separate from system command execution.
- Parse command output defensively and never shell-interpolate untrusted values.
- Prefer documented IPC and config behavior; version-gate unsupported settings.
- Use atomic file writes and preserve permissions and backups.
- Include structured errors and diagnostics without leaking secrets.
- Add tests for parsers, validation, safe file writes and behavior-bearing views.
- Keep the desktop UI native; do not introduce a browser-hosted interface or another widget toolkit.
