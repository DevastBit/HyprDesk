# Architecture

## Stack
- Rust workspace
- GTK4 native UI
- GLib/GIO integration where useful
- Hyprland IPC/CLI adapter isolated behind a core interface
- Optional D-Bus/system adapters for PipeWire, NetworkManager, BlueZ, and other services
- TOML/JSON configuration and profile storage, with schema validation

## Suggested crate boundaries
- `app`: executable, startup, application lifecycle
- `ui`: GTK widgets, navigation, view models, design tokens
- `core`: domain models, capability detection, errors, orchestration
- `hyprland`: IPC, version/capability probing, config parsing and validation
- `system`: optional system-service adapters
- `theme`: theme tokens, palette import/export, safe apply
- `storage`: config paths, backups, atomic writes, profiles

## Engineering constraints
- Keep UI responsive; use async/worker patterns for blocking system calls.
- Separate presentation from system command execution.
- Parse command output defensively and never shell-interpolate untrusted values.
- Prefer documented IPC and config behavior; version-gate unsupported settings.
- Use atomic file writes and preserve permissions.
- Include structured errors and diagnostics without leaking secrets.
- Add tests for parsers, config transformations, rollback, and capability detection.
