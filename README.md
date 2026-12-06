# HyprDesk

A lightweight, modular desktop settings and tools application built on **Noctalia Shell** and **Hyprland**. Noctalia remains the desktop foundation; HyprDesk adds optional tools and one unified settings window without replacing or patching Noctalia.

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
hyprdesk install
hyprdesk settings
```

The manager requires Python 3.11+. The graphical tools use GTK 3 widgets, but every surface and control is styled from Noctalia's active palette roles supplied by the supported plugin runtime API. GTK's desktop theme is not used as a fallback for menus, lists, tables, inputs or dialogs. The command-line manager itself uses only the Python standard library.

## Main settings window

The settings window opens centered on the primary monitor and sizes itself to the available work area. Its left navigation list and the active page content have independent vertical scrolling; the page title and window controls remain visible while scrolling. The undecorated window follows a macOS System Settings-inspired layout: a grouped navigation sidebar, compact search field, rounded window frame, macOS-style close/minimize/zoom controls, and a spacious content pane. Typography prefers SF Pro when installed and falls back to Inter/Cantarell. Surfaces and accent colors continue to follow Noctalia's live palette.


`hyprdesk settings` opens the unified HyprDesk control center. Its visual structure is inspired by macOS System Settings:

- Persistent left sidebar with Overview, Hyprland, Input, Modules, Keybinds, Windows & Workspaces, Desktop Tools, Appearance & Effects, Diagnostics and Preferences.
- Search field that finds sections by control names and topics, including gaps, blur, touchpad, gestures and keybinds.
- Content pages with a clear title, description and grouped cards.
- Module status, enable/disable and schema-driven module settings in the main window.
- Hyprland Lua configuration editor with timestamped backups, reload/error checks and automatic rollback.
- Appearance and window-behavior controls for inner/outer gaps, borders, corner radius, opacity, blur, animations, border resizing and floating-window snapping.
- Visual Window Rules editor for per-application matching by class/title/tag, with floating, workspace, monitor, size, opacity, rounding, blur, shadow, animation and focus effects. Rules use a dedicated managed Lua block, timestamped backups and automatic rollback on configuration errors.
- Visual Workspace Rules editor for assigning workspaces to monitors and controlling default/persistent behavior, layouts, gaps, borders, shadows, rounding and decorations. Uses the Hyprland 0.57 `hl.workspace_rule()` Lua API with managed-block backups and automatic rollback.
- Startup Applications manager for adding/removing user autostart entries and enabling/disabling user or system entries through user-level overrides; system autostart files are never edited.
- systemd User Services manager for listing user-session units, start/stop/restart, enable/disable and viewing recent journal logs. It invokes only `systemctl --user` and `journalctl --user`; system services are out of scope.
- Activity Center opens on a graph-only dashboard with eight live charts: CPU, RAM pressure, GPU load/hotspot, network download/upload and disk read/write. Applications and Services have dedicated sortable resource tables; application rows expand/collapse independently, and memory/I/O values automatically scale through B, KiB, MiB, GiB and TiB. User systemd services expose their CPU time, memory, task count and main PID where systemd accounting provides them. Processes, Hardware and Thermals views expose PID/PPID, per-process CPU/RSS, executable, command line, I/O counters, open-FD count, CPU frequencies, GPU clocks/VRAM/fan/power and kernel-exposed sensors. Samples refresh every two seconds with an in-session history. Process termination sends SIGTERM only after rechecking ownership; root/system processes and forced kills are not available. Metrics that the kernel, driver or service manager does not expose are shown as unavailable rather than fabricated.
- Input controls for pointer sensitivity/acceleration, focus behavior, key repeat, touchpad options and workspace swipe gestures; the user's keyboard layouts and XKB switching options are preserved.
- Per-device profiles for connected keyboards and pointing devices, including sensitivity, acceleration, natural scrolling, enable/disable and keybind handling. Profiles are validated against Hyprland's live device inventory and kept in a managed Lua block.
- Display configuration for available resolutions and refresh rates, scale, position, rotation, VRR, 8/10-bit depth and color-management presets. Changes use a 15-second preview with Keep/Revert controls and automatic rollback if not confirmed.
- HyprDesk tools continue to follow Noctalia's live runtime palette. Theme Studio exposes palette colors plus every scalar TOML theme parameter as typed visual controls (colors, dimensions, sizes, opacity, toggles, text and lists), with full JSON/TOML/CSS editing as an advanced view. Apply writes backed-up GTK 3/4 stylesheets and separate Noctalia override TOML/palette files without replacing `config.toml`; Cancel discards unsaved editor changes.
- Every HyprDesk window and dialog opens as a floating, movable and resizable Hyprland window. Tiled mode is intentionally not configurable.

The Noctalia Control Center shortcut named **HyprDesk** launches this unified window. Keybinds, window/workspace management and desktop utilities are real embedded pages in the same `Gtk.Stack`; the add/edit shortcut form is also embedded in the Keybinds page. Selecting a sidebar item never spawns a second tool window. `hyprdesk keybinds`, `hyprdesk windows` and `hyprdesk utilities` are deep-link aliases that open the same main window directly on the requested page. `hyprdesk settings --page input` and `--page hyprland` open the corresponding embedded pages. Preferences and schema-less module TOML configuration are also edited inside the main window.

## Theme Studio

Theme Studio is embedded in the unified settings window (`hyprdesk settings --page theme-studio`). The installer copies the bundled theme packages into the application data directory so the picker is populated on installed systems. It includes macOS, Sonoma, Graphite, Midnight and Aurora presets, loads the active theme (falling back to macOS) and its current light/dark values whenever the page opens. Create a new theme or duplicate any bundled/user theme; both operations create independent user-owned packages and leave built-in sources untouched. Theme names are stored as metadata.

The Visual tab edits the palette color roles. Palette JSON edits the complete selected light/dark palette object. Theme files exposes every editable `.json`, `.toml` and `.css` file in the package, including Noctalia theme configuration, plugin configuration and stylesheets, through a lightweight syntax-colored editor. The editor has GitHub Dark and GitHub Light color schemes, validates JSON/TOML and basic CSS structure, and limits files to 1 MiB. Every save creates a backup under `$XDG_STATE_HOME/hyprdesk/theme-backups/`; editing a built-in theme automatically creates a user copy. Applying a palette writes generated stylesheets to `~/.config/gtk-3.0/gtk.css` and `~/.config/gtk-4.0/gtk.css`; existing files are backed up first. GTK applications may need restarting to reload their styles.

Theme Studio applies the selected palette to GTK 3 and GTK 4 stylesheets and toolkit settings, generates a shared Qt QPalette color scheme for qt5ct/qt6ct, updates existing qt5ct/qt6ct configurations without replacing unrelated keys, and writes a managed Hyprland Lua block for active/inactive borders, border width, rounding and cursor environment settings. The selected palette is also applied immediately to the open HyprDesk window. When Noctalia is running, Theme Studio uses its documented IPC to persist the selected custom palette and light/dark mode, then reloads the merged config so saved GUI settings do not silently mask the chosen theme. The system.toml file in every preset exposes font family/size, optional installed icon and cursor themes, cursor size, Qt platform-theme selection, Hyprland border size and rounding as typed visual controls.

Qt widgets use the generated QPalette when the matching qt5ct/qt6ct platform-theme plugin is installed and selected for that Qt major version. Since Qt 5 and Qt 6 require different platform-theme plugins, system.toml lets you select the plugin appropriate to the applications in your session; the default writes the qt5ct:qt6ct fallback chain into the managed Hyprland Lua block; setting platform_theme to an empty string preserves an existing choice. Qt Quick, custom-painted applications, apps with hard-coded colors, sandboxed apps without access to the generated theme, and applications that override their palette may ignore parts of the system palette. GTK/Qt applications generally need restarting; Hyprland applies its managed Lua settings on reload, and Noctalia loads its isolated TOML override and palette after reload/restart. Terminal emulators and application-specific syntax themes remain independently configurable because they do not share a universal toolkit palette.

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
hyprdesk windows
hyprdesk utilities
hyprdesk services
hyprdesk settings --page services
hyprdesk settings --page input
hyprdesk settings --page hyprland
hyprdesk keybind list
hyprdesk uninstall
```

Run the manager tests with:

```bash
python3 -m unittest discover -s tests -v
```

Global settings are stored under `$XDG_CONFIG_HOME/hyprdesk/settings.toml`. Per-module settings are stored under `$XDG_CONFIG_HOME/hyprdesk/modules/`. Runtime module state is stored under `$XDG_STATE_HOME/hyprdesk/`. Module settings are declared in each module manifest and rendered as native controls in the settings window; values are validated and saved atomically. If a module is active, applying settings reruns its idempotent enable action and rolls back the saved values if applying fails.

## Noctalia integration

The HyprDesk Noctalia plugin adds a Control Center shortcut, a native dashboard panel, and an in-process theme-sync service. The service reads Noctalia's full active palette through `noctalia.getColor()` and writes changes only when a role changes; all open GTK tools watch the shared cache and restyle live. The shortcut and panel also sync immediately before launching a tool. No Noctalia source patch is applied, and no Noctalia source files are modified.

The plugin requires Noctalia 5.6.0 / plugin API 56. Add the HyprDesk shortcut from Noctalia's Control Center shortcut settings after enabling the plugin.

## Current tools

### Window Switcher Zoom

Uses Noctalia's native window switcher and Hyprland's Lua integration. It does not replace the switcher, patch Noctalia, or run a daemon.

- `Alt+Tab`: open Noctalia's native switcher scoped to the workspace currently shown on the monitor.
- `Alt+Shift+Tab`: reverse selection.
- Releasing Alt, pressing Enter, or clicking a thumbnail commits the selection; Hyprland maximizes the selected window.
- `Escape`: cancel without maximizing.
- `Super+M`: restore the active maximized window by default; the shortcut is configurable.
- Hovering a thumbnail does not focus or resize the real window.
- Real fullscreen is never requested; the integration uses maximized state and respects reserved panel/dock space.

The module's visual settings page currently provides switcher timeout, maximize behavior and restore-shortcut selection. Changes regenerate only the managed Lua integration and reload Hyprland.

Requirements: Hyprland 0.57.x with Lua configuration support, Noctalia IPC, `python3`, `hyprctl` and `noctalia`.

### Activity Center

The Activity Center landing page contains only eight live graphs (CPU, RAM pressure, GPU load/hotspot, network RX/TX and disk read/write); selecting a graph opens its device-level details in a dialog. Applications, Services, Processes, Hardware and Thermals are separate views. The Applications table groups running processes by desktop launcher, shows live CPU, memory, read/write counters and supports sorting on every column; each application has its own independent expand/collapse control. Resource values are displayed in automatically scaled binary units. The Services table lists user systemd units with state, CPU usage, memory, task count, main PID and description, with sortable headers. The process inspector exposes command line, executable path, RSS, state, file-descriptor count and cumulative I/O. Hardware details include CPU model/frequencies, AMDGPU metrics where sysfs exposes them, RAM breakdown, per-device disk throughput, per-interface network rates and hwmon temperatures/fan speeds. Sampling is local and runs every two seconds while the page is open; no background daemon is installed.\n\n### Power & Session

The embedded Power & Session page reports battery and external-power information from sysfs, changes supported power profiles with `powerprofilesctl`, starts/stops or enables/disables the user `hypridle.service`, and provides explicit Lock Screen and Suspend actions. Unsupported hardware or missing commands are reported without installing services or editing unrelated system configuration. Open it with `hyprdesk settings --page power`.

### Audio & Network

Audio and connectivity controls are available as an embedded page in the main control center. It can set the default PipeWire output volume and mute state through `wpctl`, toggle Wi-Fi through NetworkManager (`nmcli`), and power Bluetooth through BlueZ (`bluetoothctl`). The page detects missing optional tools and reports that subsystem unavailable rather than installing services or changing system configuration. Open it with `hyprdesk settings --page audio-network`.

### App Switcher

The Noctalia-native Alt+Tab thumbnail switcher integration has its own page in the main HyprDesk control center (`hyprdesk settings --page switcher` or `hyprdesk switcher`). From this page you can enable/disable the managed Hyprland integration and configure its supported behavior: switcher timeout, maximize-on-selection and restore shortcut. Thumbnail layout, card appearance and native selection behavior remain owned by Noctalia to avoid competing settings.

### Window and Workspace Manager

A user-launched GTK overview for live Hyprland window and workspace management.

- Lists windows with title, application class, workspace, monitor and state.
- Focuses, normally closes, floats/tiles, maximizes, pins, minimizes to a dedicated HyprDesk special workspace, restores to the original workspace and moves selected windows.
- Provides a clickable workspace overview grid and a detailed workspace table.
- Shows connected displays with model, resolution, refresh rate, scale, transform, position, available modes and focus state; a selected output can receive focus.
- Switches runtime layouts between Dwindle, Master and Scrolling and adjusts the active split ratio.
- Focuses, creates, renames and moves workspaces between monitors.
- Available through the main settings page and `hyprdesk windows`.
- Explicit refresh only; no daemon, polling loop or Hyprland configuration edits.
- Includes an on-demand System Diagnostics page with Hyprland version, configuration errors, connected displays, open windows and workspaces; the report can be copied to the clipboard.

### Desktop Utilities

Optional Wayland clipboard and screenshot tools, available from the main settings page and CLI.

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

### Visual Keybind Manager

A native GTK editor for Hyprland shortcuts.

- Lists active keybinds reported by `hyprctl binds -j`.
- Adds, edits and deletes HyprDesk-managed shortcuts with a visual form and keyboard shortcut capture.
- Allows confirmed overrides while preserving the original binding for restoration.
- Searches the live list and flags collisions with managed shortcuts.
- Uses a dedicated generated Lua file and a clearly marked import in `hyprland.lua`; it never rewrites unrelated user keybind declarations.
- Changes are written atomically and trigger a Hyprland reload; failed reloads restore the previous managed data.
- No daemon or third-party keybind manager is required.

Enable its integration from HyprDesk Modules before using managed shortcuts. CLI operations are also available:

```bash
hyprdesk keybind list
hyprdesk keybind add --key "SUPER + RETURN" --dispatcher exec --args "kitty" --description "Open terminal"
hyprdesk keybind add --key "SUPER + RETURN" --dispatcher exec --args "foot" --override --description "Override terminal shortcut"
hyprdesk keybind delete open-terminal
```

## Development

```bash
python3 -m unittest discover -s tests -v
```

The UI currently uses GTK 3 widgets, with all control colors mapped from Noctalia's documented palette roles; the stylesheet is validated by GTK 3 itself in CI, including sidebar contrast. HyprDesk does not change GTK's system theme or dark-mode preferences. It does not add a daemon or a new toolkit dependency. See [docs/architecture.md](docs/architecture.md) for runtime boundaries and module contracts.
