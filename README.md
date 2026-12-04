# Noctalia Window Switcher Zoom

A standalone Hyprland Lua integration for Noctalia Shell. Noctalia continues to own its built-in window switcher, thumbnails, selection and activation. Hyprland handles only the focus-commit event and maximize/restore operation.

No Noctalia source patch, rebuild, plugin, replacement switcher, daemon, polling loop or additional screenshot process is used.

## Behavior

- `Alt+Tab`: open Noctalia's native switcher scoped to the workspace currently shown on the monitor.
- `Alt+Shift+Tab`: same switcher, reverse order.
- Releasing Alt, pressing Enter, or clicking a thumbnail commits the selection. When the real active window changes, Hyprland maximizes it.
- Hovering a thumbnail does not focus or resize the real window. This integration does not add hover-to-select: Noctalia's documented selection methods remain keyboard navigation and clicking a card.
- `Escape`: cancel without maximizing.
- `Super+M`: restore the active maximized window to its previous geometry.
- When focus moves away from a window maximized by this integration, it is restored before the newly selected window is maximized.
- Real fullscreen is never requested. The integration uses `mode = "maximized"`, never `mode = "fullscreen"`. Already-maximized and real-fullscreen windows are left alone.

Maximize uses Hyprland's maximized state, respecting workspace usable area and reserved space for panels and docks.

## Requirements

- Hyprland 0.57.x with Lua configuration support.
- Noctalia Shell with IPC available.
- Existing `~/.config/hypr/hyprland.lua`.
- `python3`, `hyprctl`, and `noctalia`.

## Install

```bash
git clone https://github.com/DevastBit/HyprDesk.git
cd HyprDesk
chmod +x install.sh
./install.sh install
```

The installer places `~/.config/hypr/noctalia-window-zoom.lua`, adds a clearly marked import block to the end of `hyprland.lua`, then reloads Hyprland. It rolls back its changes if the reload fails.

While installed, this integration owns `Alt+Tab`, `Alt+Shift+Tab`, and `Super+M`. Existing binding lines in `hyprland.lua` are not deleted; they become active again when the managed import is removed and Hyprland is reloaded.

## Uninstall

```bash
./install.sh uninstall
```

Uninstall removes only the managed import block, the module installed by this project, and its own state marker. Other Hyprland settings and Noctalia configuration remain untouched.

## Resource use

The integration registers callbacks in Hyprland's existing Lua runtime. A safety timeout is armed only while the switcher is open. There is no resident daemon or continuous polling.
