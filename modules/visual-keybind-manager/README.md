# Visual Keybind Manager

This is a native HyprDesk module. It does not depend on or fork third-party keybind editors.

## Safety model

HyprDesk reads active bindings from `hyprctl binds -j`. Existing config declarations and Lua callback bodies are never rewritten. To change an existing shortcut, select it and confirm an override. The generated file unbinds that key after the original config is loaded and installs the new dispatcher action. Removing the override or disabling this module removes only HyprDesk's marked import, so the original binding becomes active again after reload.

When an active shortcut is edited to use a different key, the generated integration unbinds the original key and binds the new one. The original definition remains untouched and returns when the override is removed.

The generated integration is stored at `$XDG_CONFIG_HOME/hyprdesk/keybinds.lua`; the shortcut data is stored separately in `keybinds.json`. The import is bounded by unique markers in the main Hyprland Lua config. Writes are atomic, preserve the main config's permissions, and refuse symlink replacement or unowned generated files. A failed reload rolls back the previous generated content and managed data.

## Requirements

- Python 3.11 and `hyprctl` for the backend.
- PyGObject with GTK 3 and GDK 3 for the visual editor and keyboard capture.

## Use

Open the editor from the Noctalia HyprDesk dashboard or run:

```bash
hyprdesk keybinds
```

List active and managed bindings:

```bash
hyprdesk keybind list
```

The module is disabled by default. Enable it in HyprDesk's module manager to apply managed bindings. You can still prepare and edit bindings while it is disabled; they are marked inactive until the module is enabled.

## Supported operations

- Search active and managed shortcuts.
- Capture a key combination directly from the keyboard instead of typing its name.
- Add a new dispatcher binding.
- Select an existing active binding and create a confirmed override.
- Edit or delete HyprDesk-managed bindings.
- Inspect the active key, dispatcher, arguments, description and submap reported by Hyprland.

There is no background service or polling process.
