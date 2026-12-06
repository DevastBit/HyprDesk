# Visual Keybind Manager

This is a native HyprDesk module. It does not depend on or fork third-party keybind editors.

## Safety model

HyprDesk reads active bindings from `hyprctl binds -j` and scans Lua source files for matching literal `hl.bind(...)` declarations. Existing config declarations and Lua callback bodies are never rewritten. To change an existing shortcut, select it and confirm an override. The generated file unbinds that key after the original config is loaded and installs the new dispatcher action.

The generated integration is stored at `$XDG_CONFIG_HOME/hyprdesk/keybinds.lua`; shortcut data is stored separately in `keybinds.json`. The import is bounded by unique markers in the main Hyprland Lua config. Writes are atomic, preserve the main config's permissions, and refuse symlink replacement or unowned generated files. A failed reload rolls back the previous generated content and managed data.

Removing a global override or disabling this module removes only HyprDesk's marked import, so the original binding becomes active again after reload. Submap edits are migrated only when every source action can be reconstructed safely; the original action is retained as a backup and can be restored from the editor.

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

## Editing shortcuts

- Select a row and choose **Edit / Override**, or double-click the row.
- Existing Hyprland shortcuts are never rewritten in their original source files. Edits are stored as reversible HyprDesk overrides.
- Use dispatcher presets for common actions, or enter a typed Lua dispatcher path directly.
- Use **Advanced Lua expression** for a custom callback. A custom expression replaces the dispatcher and argument fields.
- Add a description to make the purpose of a shortcut clear in the list and in Hyprland.
- The editor exposes the key, command or dispatcher arguments, submap, submap reset target, and bind flags.
- Device-specific binds support an inclusive device list.
- Use **Capture** for keyboard shortcuts. Mouse and keycode binds can be entered manually.
- The GTK window inherits the user's GTK theme and includes a standard close control.

## Source inspection

The source scanner resolves simple local and global string constants, command variables, descriptions, typed dispatcher calls, and supported bind flags. It does not execute or evaluate configuration code to guess what a callback does.

A Lua callback can contain arbitrary logic. The manager shows its source expression and detected dispatcher calls when possible. If the source cannot be resolved, the editor marks it as unresolved and requires an explicit action or trusted Lua expression. Local variables from the original config are not in scope in the generated file; custom expressions should use globals or self-contained code.

## Submaps and flags

The editor supports the Hyprland bind flags `locked`, `release`, `click`, `drag`, `long_press`, `repeating`, `non_consuming`, `auto_consuming`, `transparent`, `ignore_mods`, `mouse`, `submap_universal`, `dont_inhibit`, `allow_input_capture`, and per-device filters. It also exposes the submap and its reset target.

When a source-owned submap is edited, the manager migrates the complete submap only if every binding can be reconstructed from a direct typed dispatcher call. It preserves the submap reset target, descriptions, and supported flags. Original actions are stored as backups; deleting a migrated override restores its original action.

Migration is refused when a submap contains opaque callbacks, unresolved expressions, dynamic reset targets, or multiple actions on the same key. This avoids silently dropping behavior. Global shortcuts with multiple actions require one explicit custom Lua callback that reproduces those actions.

There is no background service or polling process.
