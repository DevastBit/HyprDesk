# Noctalia Dashboard

This module adds a HyprDesk dashboard to Noctalia without changing Noctalia's source or installing a separate system daemon. A lightweight in-process Noctalia service keeps the active palette synchronized for open GTK tools.

## What it adds

- A HyprDesk shortcut tile in Noctalia's Control Center shortcuts.
- A floating panel listing the installed HyprDesk modules.
- A configurable **HyprDesk Monitor** desktop widget with live CPU, GPU, memory, storage and network charts, including temperature overlays.
- Direct **Keybinds**, **Windows** and **Utilities** actions for the visual keybind editor, window/workspace manager, and clipboard/screenshot tools.
- Enable and disable actions for each module.
- In-panel controls for each module's declared boolean, integer, choice and text settings.
- On-demand quick controls for volume, brightness, Wi-Fi, Bluetooth, night light, caffeine, Do Not Disturb, and theme mode.
- Direct shortcuts to Noctalia's native clipboard history and region screenshot panels.
- An Appearance Settings action that opens Noctalia's native theme settings.
- A button that opens the detailed HyprDesk settings manager for global preferences and fallback configuration.

Quick controls call Noctalia's documented IPC commands only after a button is pressed. They use Noctalia's own services and OSDs; HyprDesk does not create duplicate audio, brightness, wireless or night-light services.

The panel reads module status by invoking `hyprdesk module list --json` only when opened or refreshed. It reads each module's declared settings with `hyprdesk module configure <id> --json` and applies changes through `hyprdesk module set <id> <key> <value>`. It does not poll or keep a process running.

## Requirements

- Noctalia Shell with plugin API 56 (Noctalia 5.6.0).
- The `hyprdesk monitor --json` command (installed by the current HyprDesk release).
- The `noctalia` IPC command.
- HyprDesk installed and `hyprdesk` available in PATH.

## Manual controls

Open the panel with:

```bash
noctalia msg panel-toggle devastbit/hyprdesk:dashboard
```

Add the HyprDesk shortcut from Noctalia's Control Center shortcuts settings.


The Noctalia service reads the active palette through the runtime API (`noctalia.getColor`) and updates the shared palette cache only when a color changes. Open GTK tools watch that cache and restyle themselves live. The panel and shortcut also perform an immediate sync before launching a detailed tool. Every tool window and dialog is forced to floating mode through Hyprland's Lua dispatcher. The UI consumes the full Noctalia palette role set, including layered surfaces, primary/secondary/tertiary containers, text, interactive states, outline, shadow and error colors. Menus, list rows, tree tables, tabs, switches, text inputs, popovers, scrollbars and dialogs all share that palette. GTK's system theme and dark-mode preferences are not changed.