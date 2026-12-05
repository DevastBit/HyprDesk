# HyprDesk architecture

HyprDesk is a user-level desktop settings and tools application layered on Noctalia and Hyprland. It is not a replacement shell.

## Runtime layers

1. **Noctalia** owns the panel, dock, notifications, widgets and shell surfaces.
2. **Hyprland** owns windows, workspaces, focus, input bindings and compositor operations.
3. **HyprDesk modules** add narrowly scoped features using supported Noctalia IPC, Hyprland Lua APIs or standalone user-launched applications.
4. **HyprDesk Settings** is the standalone GTK 3 control-center application. It provides a macOS System Settings-inspired sidebar, navigation, search, overview, module management and application preferences.
5. **Noctalia shortcut** is only an entry point: clicking the HyprDesk Control Center tile starts `hyprdesk settings`. It does not host the application UI in a shell panel.

## Settings application

The main window uses a persistent left navigation rail and a content stack. Its sections are Overview, Modules, Keybinds, Windows & Workspaces, Desktop Tools, Appearance and Preferences. Module lifecycle and schema-driven module settings are managed in the main window. The detailed keybind, window/workspace and desktop utility editors are currently launched as focused GTK tool windows; they remain separate until their UI logic is extracted into reusable embeddable page components.

The UI follows the active Noctalia GTK palette through `core/gtk_theme.py`. Its visual styling uses GTK CSS and adds no new runtime dependency.

The startup window mode is configurable in global preferences and defaults to `floating`. On map, the application makes a one-shot Hyprland IPC lookup for its toplevel and dispatches `setfloating` or `settiled` according to the saved preference. No persistent window rule or Hyprland configuration edit is installed.

## Module contract

Each module lives in `modules/<module-id>/` and has a `module.toml` manifest.

Required fields:

- `id`: stable identifier matching the directory name.
- `name`: user-facing name.
- `description`: concise purpose.
- `category`: settings group.
- `version`: module version.
- `enable`: argv array for installation/activation.
- `disable`: argv array for deactivation/removal.

Optional fields:

- `enabled_by_default`: whether `hyprdesk install` activates it.
- `enabled_marker`: a filesystem marker used to detect installations made before the manager.
- `settings_schema`: declarative controls rendered in the main settings window.

Commands are executed directly without a shell, except when the manifest explicitly invokes one. The manager substitutes only `{root}`, `{module_dir}` and `{state}`.

## Persistence

- Global preferences: `$XDG_CONFIG_HOME/hyprdesk/settings.toml`
- Module preferences: `$XDG_CONFIG_HOME/hyprdesk/modules/<module-id>.toml`
- Module state: `$XDG_STATE_HOME/hyprdesk/modules.json`

The manager never writes into Noctalia's source tree. A module owns and documents its own Hyprland/Noctalia integration and must remove only changes it can positively identify as managed.

## Resource policy

- No always-on manager daemon.
- No periodic polling.
- Settings UI runs only when opened.
- Prefer existing Noctalia and Hyprland facilities over duplicate implementations.
- Optional modules must remain independently disableable.

## Lifecycle expectations

A module must make enable/disable idempotent, preserve user-owned files, back up modified configuration, validate changes before reload, and roll back if validation/reload fails. The manager records enabled state only after the module action succeeds.

## Window and workspace manager

The optional `window-workspace-manager` module provides a GTK 3 interface and CLI backed by `hyprctl`. It reads clients, workspaces and monitors only when the user opens or refreshes the tool. All operations target validated window addresses and explicit workspace selectors. The Displays tab reads detailed monitor metadata and can focus a selected output. The Diagnostics page builds a read-only report on demand, including compositor version, configuration errors, displays, windows and workspaces; it does not run a background monitor. The module does not modify Hyprland or Noctalia configuration and does not start a resident process.

## Noctalia-owned quick controls

Volume, brightness, Wi-Fi, Bluetooth, night light, caffeine, DND and theme mode remain owned by Noctalia. HyprDesk does not duplicate their services or poll their state. The HyprDesk Noctalia plugin contributes a Control Center shortcut that launches the standalone application with Noctalia's supported detached-process API.
