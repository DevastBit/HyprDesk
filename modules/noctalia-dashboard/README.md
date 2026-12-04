# Noctalia Dashboard

This module adds a small HyprDesk dashboard to Noctalia without changing Noctalia's source or installing a background service.

## What it adds

- A HyprDesk shortcut tile in Noctalia's Control Center shortcuts.
- A floating panel listing the installed HyprDesk modules.
- Enable and disable actions for each module.
- A button that opens the detailed GTK settings manager.

The panel reads module status by invoking `hyprdesk module list --json` only when opened or refreshed. It does not poll or keep a process running.

## Requirements

- Noctalia Shell with plugin API 56 (Noctalia 5.6.0).
- The `noctalia` IPC command.
- HyprDesk installed and `hyprdesk` available in PATH.

## Manual controls

Open the panel with:

```bash
noctalia msg panel-toggle devastbit/hyprdesk:dashboard
```

Add the HyprDesk shortcut from Noctalia's Control Center shortcuts settings.
