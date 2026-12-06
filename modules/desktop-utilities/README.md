# Desktop Utilities

On-demand clipboard text and screenshot tools for Wayland. No background process or clipboard history daemon is installed.

## Features

- Read the current text clipboard into an editable text area.
- Copy edited text to the Wayland clipboard or clear the clipboard.
- Capture the full screen with grim.
- Select a region with slurp and capture it with grim.
- Save screenshots under `$XDG_PICTURES_DIR/Screenshots`, or `~/Pictures/Screenshots` when unset.

## Requirements

- `wl-clipboard` for `wl-copy` and `wl-paste`.
- `grim` for screenshots.
- `slurp` for region selection.
- GTK 3 and python-gobject for the graphical interface.

## Usage

Enable the optional module from the HyprDesk dashboard or GTK settings, then run:

```bash
hyprdesk utilities
hyprdesk clipboard show
hyprdesk clipboard copy "Copied from HyprDesk"
hyprdesk clipboard clear
hyprdesk screenshot full
hyprdesk screenshot region
```

Clipboard reads and writes are explicit user actions. Clipboard content is not logged or stored by HyprDesk. Screenshot files are created with unique timestamped names; existing files are never overwritten.
