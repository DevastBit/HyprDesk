# HyprDesk architecture

HyprDesk is a user-level tool suite layered on Noctalia and Hyprland. It is not a replacement shell.

## Runtime layers

1. **Noctalia** owns the panel, dock, notifications, widgets and shell surfaces.
2. **Hyprland** owns windows, workspaces, focus, input bindings and compositor operations.
3. **HyprDesk modules** add narrowly scoped features using supported Noctalia IPC, Hyprland Lua APIs or standalone user-launched applications.
4. **HyprDesk Manager** discovers module manifests, tracks lifecycle state and opens the settings interface.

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
- `settings_schema`: future declarative controls for the settings UI.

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

The optional `window-workspace-manager` module provides a GTK 3 interface and CLI backed by `hyprctl`. It reads clients, workspaces and monitors only when the user opens or refreshes the tool. All operations target validated window addresses and explicit workspace selectors. The module does not modify Hyprland or Noctalia configuration and does not start a resident process.


## Noctalia-native quick controls

The Noctalia dashboard invokes documented Noctalia 5.6 IPC commands only in response to explicit button presses. Volume, brightness, Wi-Fi, Bluetooth, night light, caffeine, DND and theme mode remain owned by Noctalia; HyprDesk does not duplicate their services or poll their state.


## Unified Noctalia access and GTK theme

The Noctalia Dashboard plugin is the central entry point for module lifecycle controls, quick shell actions and launchers for detailed HyprDesk tools. Full editors remain separate windows where their workspace is too large for a shell panel.

Before launching a GTK tool, the plugin reads the active Noctalia palette through the supported `noctalia.getColor()` and `noctalia.isDarkMode()` APIs, then sends the validated palette to `hyprdesk theme sync`. GTK applications use the shared CSS provider in `core/gtk_theme.py`. The palette cache is user-local and does not modify Noctalia configuration or install a background service.
