# HyprDesk

A lightweight, modular tool suite built on top of **Noctalia Shell** and **Hyprland**. Noctalia remains the desktop foundation; HyprDesk adds optional tools and a unified settings manager without replacing or patching Noctalia. No Noctalia source patch or rebuild is required.

## Design goals

- Reuse Noctalia and Hyprland instead of building another desktop shell.
- Keep each tool independently installable, configurable, disableable and removable.
- Avoid resident daemons, polling loops and unnecessary background processes.
- Preserve user configuration and use reversible, narrowly scoped changes.
- Keep upstream projects untouched; integrations live in this repository.

## Install the manager

From a clone of this repository:

```bash
bash setup.sh
```

Then run:

```bash
hyprdesk install
hyprdesk settings
```

The manager requires Python 3.11+. The graphical settings window uses GTK 3 through python-gobject. The command-line manager itself uses only the Python standard library.

## Commands

```bash
hyprdesk list
hyprdesk module list
hyprdesk module enable window-zoom
hyprdesk module disable window-zoom
hyprdesk module update window-zoom
hyprdesk module configure window-zoom
hyprdesk module configure window-zoom --json
hyprdesk module set window-zoom restore_keybind "SUPER + SHIFT + M"
hyprdesk configure
hyprdesk settings
hyprdesk keybinds
hyprdesk keybind list
hyprdesk uninstall
```

Run the manager tests with:

```bash
python3 -m unittest discover -s tests -v
```

Global settings are stored under `$XDG_CONFIG_HOME/hyprdesk/settings.toml`. Per-module settings are stored under `$XDG_CONFIG_HOME/hyprdesk/modules/`. Runtime module state is stored under `$XDG_STATE_HOME/hyprdesk/`. Module settings are declared in each module manifest and rendered as native controls in the GTK settings window; values are validated and saved atomically. If a module is active, applying settings reruns its idempotent enable action and rolls back the saved values if applying fails.

## Current modules

### Noctalia Dashboard

Adds a HyprDesk tile to Noctalia's Control Center shortcuts and a floating dashboard panel. The panel provides native Noctalia quick controls for volume, brightness, wireless, night light, caffeine, DND and theme mode; launches the visual keybind, window/workspace and desktop utilities tools; lists installed modules; and renders each module's declared settings as native Noctalia controls. The Noctalia panel is the central entry point for quick controls, module management and all desktop tools. GTK tools launched from the panel receive the active Noctalia palette and apply matching colors to their windows; they remain separate windows only where a full editor or detailed workspace view needs more room. The GTK manager remains available for global preferences.

- Uses Noctalia's supported local plugin-source mechanism.
- No Noctalia source files are patched.
- The panel reads status only when opened or refreshed; it has no service or polling loop.
- Requires Noctalia 5.6.0 / plugin API 56 and an active Noctalia IPC session when enabling the module.
- Open it from the Control Center shortcut or with `noctalia msg panel-toggle devastbit/hyprdesk:dashboard`.

### Window Switcher Zoom

Uses Noctalia's native window switcher and Hyprland's Lua integration. It does not replace the switcher, patch Noctalia, or run a daemon.

- `Alt+Tab`: open Noctalia's native switcher scoped to the workspace currently shown on the monitor.
- `Alt+Shift+Tab`: reverse selection.
- Releasing Alt, pressing Enter, or clicking a thumbnail commits the selection; Hyprland maximizes the selected window.
- `Escape`: cancel without maximizing.
- `Super+M`: restore the active maximized window by default; the shortcut is configurable.
- Hovering a thumbnail does not focus or resize the real window.
- Real fullscreen is never requested; the integration uses maximized state and respects reserved panel/dock space.

The module's visual settings page currently provides:

- Switcher timeout (5–180 seconds).
- Enable or disable maximizing the selected window.
- Choose the restore shortcut (`Super+M`, `Super+Shift+M` or `Super+Alt+M`).

Changes are applied by regenerating only the managed Lua integration and reloading Hyprland. No Noctalia files are changed.

Requirements: Hyprland 0.57.x with Lua configuration support, Noctalia IPC, `python3`, `hyprctl`, and `noctalia`.

The existing standalone installer remains available:

```bash
./install.sh install
./install.sh uninstall
```

The module manager invokes that same installer and preserves its rollback behavior.

### Window and Workspace Manager

A user-launched GTK overview for live Hyprland window and workspace management.

- Lists windows with title, application class, workspace, monitor and state.
- Focuses, normally closes, floats/tiles, maximizes, pins, minimizes to a dedicated HyprDesk special workspace, restores to the original workspace and moves selected windows.
- Provides a clickable workspace overview grid and a detailed workspace table with monitor, window count and last active title.
- Switches runtime layouts between Dwindle, Master and Scrolling and adjusts the active split ratio.
- Focuses, creates, renames and moves workspaces between monitors.
- Available from the Noctalia HyprDesk dashboard, unified GTK settings and `hyprdesk windows`.
- Explicit refresh only; no daemon, polling loop or Hyprland configuration edits.

Enable the optional module from the dashboard or Settings before using the graphical manager. CLI commands are also available:

```bash
hyprdesk windows
hyprdesk window list
hyprdesk window focus 0x123456
hyprdesk window move 0x123456 name:Web
hyprdesk window minimize 0x123456
hyprdesk window restore 0x123456
hyprdesk window restore-all
hyprdesk workspace list
hyprdesk workspace create Web
hyprdesk workspace focus name:Web
hyprdesk workspace rename 2 Code
hyprdesk workspace move-monitor 2 DP-1
hyprdesk layout current
hyprdesk layout set master
hyprdesk layout split 0.05
```

### Desktop Utilities

Optional Wayland clipboard and screenshot tools, available from the Noctalia dashboard, GTK settings and CLI.

- Read, edit, copy and clear text clipboard content on demand using `wl-clipboard`.
- Capture full-screen or selected-region screenshots with `grim` and optional `slurp`.
- Save timestamped screenshots under `Pictures/Screenshots` without overwriting existing files.
- Clipboard content is never stored or logged; no clipboard-history daemon is installed.

Requirements: `wl-clipboard`, `grim`, optional `slurp`, GTK 3 and python-gobject.

```bash
hyprdesk utilities
hyprdesk clipboard show
hyprdesk clipboard copy "Hello from HyprDesk"
hyprdesk clipboard clear
hyprdesk screenshot full
hyprdesk screenshot region
```

GTK tool windows synchronize the active Noctalia color roles (surface, text, accent, outline, hover and error) before launch and apply them through a shared GTK CSS provider. The palette is cached under `$XDG_CACHE_HOME/hyprdesk/`; no Noctalia configuration files are modified.

### Visual Keybind Manager

A native GTK editor for Hyprland shortcuts, also launchable from the Noctalia HyprDesk dashboard.

- Lists active keybinds reported by `hyprctl binds -j`, including modifier, dispatcher, arguments, submap and description when exposed by Hyprland.
- Adds, edits and deletes HyprDesk-managed shortcuts with a visual form and keyboard shortcut capture.
- Lets you select an existing active shortcut and create a confirmed HyprDesk override for it. The original Lua config is not rewritten; removing the override restores the original binding on reload.
- Integrates into both the Noctalia dashboard and the unified GTK settings window.
- Searches the live list and flags collisions with managed shortcuts.
- Uses a dedicated generated Lua file and a clearly marked import in `hyprland.lua`; it never rewrites unrelated user keybind declarations or imported configuration files.
- Changes are written atomically and trigger a Hyprland reload; failed reloads restore the previous managed data.
- Existing user-defined bindings are never rewritten in place. They can be overridden from the editor after an explicit confirmation; the original definition is preserved and returns when the override is deleted or the module is disabled. Arbitrary Lua callback bodies remain source-preserved.
- No daemon, polling process or third-party keybind manager is required.

Enable the module from HyprDesk Settings or the dashboard, then open the editor with `hyprdesk keybinds`. The module is disabled by default because enabling it adds a marked import to the user's Hyprland Lua config. Disable it to remove only that import and its generated file.

CLI operations are also available:

```bash
hyprdesk keybind list
hyprdesk keybind add --key "SUPER + RETURN" --dispatcher exec --args "kitty" --description "Open terminal"
hyprdesk keybind add --key "SUPER + RETURN" --dispatcher exec --args "foot" --override --description "Override terminal shortcut"
hyprdesk keybind add --key "SUPER + SHIFT + RETURN" --replaces-key "SUPER + RETURN" --dispatcher exec --args "foot" --override --description "Move terminal shortcut"
hyprdesk keybind update open-terminal --key "SUPER + SHIFT + RETURN" --dispatcher exec --args "foot"
hyprdesk keybind delete open-terminal
```
## Roadmap

- Unified module and settings manager with schema-driven per-module controls (implemented foundation).
- Window controls, switcher, minimize/restore and layout tools.
- Workspace and overview tools.
- Visual keybind editor (managed editing and safe overrides implemented; arbitrary Lua callback bodies remain source-preserved).
- Noctalia-integrated quick settings and appearance controls.
- Optional utilities such as clipboard and screenshot tools.

Features are added as tested modules; roadmap entries are not advertised as implemented until they exist. Run `hyprdesk module update <module-id>` to reapply or refresh an enabled module after updating HyprDesk.
