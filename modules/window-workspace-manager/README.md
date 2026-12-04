# Window and Workspace Manager

A user-launched GTK overview for Hyprland windows and workspaces. It uses `hyprctl` on demand and has no daemon or polling loop.

## Features

- List windows with title, application class, workspace, monitor and state.
- Focus, normally close, float/tile, maximize and pin a selected window.
- Minimize a window to a dedicated HyprDesk special workspace and restore it to its original workspace.
- Restore all windows minimized by HyprDesk; disabling the module attempts to restore them first.
- Move a window to a numeric or named workspace without switching away.
- Browse a clickable workspace overview grid and a detailed workspace list with monitor, window count and last active title.
- Switch the runtime layout between Dwindle, Master and Scrolling and adjust the active split ratio.
- Focus, create and rename workspaces.
- Move a workspace to a selected monitor.
- Refresh live state explicitly; double-click a row to focus it.

## Usage

Enable the optional module from HyprDesk Settings or the Noctalia dashboard, then run:

```bash
hyprdesk windows
hyprdesk window minimize 0x123456
hyprdesk window restore 0x123456
hyprdesk window restore-all
```

The module only creates an XDG state marker. It does not edit Hyprland or Noctalia configuration. Runtime layout changes are sent through `hyprctl keyword` and are not persisted into your configuration.

## Requirements

- Hyprland with `hyprctl` available in the active session.
- Python 3.11+.
- GTK 3 introspection through python-gobject for the graphical window.

The command-line backend can also be imported by other HyprDesk tools. Window addresses are validated before dispatching commands; close actions send a normal close request, never SIGKILL.
