# macOS theme for Noctalia

A drop-in theme that makes Noctalia v5.x look like macOS: translucent menu bar,
floating magnifying Dock, Spotlight-style launcher, Cmd+Tab switcher, banner
notifications, bottom-center HUD, and Apple system colors in light and dark.
Written against the Noctalia v5.5.0 documentation.

## Install

```sh
cd theme/macos
./install.sh                # theme + palette
./install.sh --with-plugin  # also route control-center/clock clicks to NoctaliaPanel
```

Files land in `~/.config/noctalia/` (`macos.toml`, `palettes/macOS.json`).
Existing files are backed up as `*.bak`. Noctalia hot-reloads the config.

If a value seems ignored, check `~/.local/state/noctalia/settings.toml`:
values saved from the Settings GUI are loaded last and win over `macos.toml`.

## What maps to what

| macOS element | Noctalia setting |
|---|---|
| Menu bar (translucent, full width, top) | `[bar.default]` thickness 28, `background_opacity = 0.6`, `compositor_blur`, no radius |
| Apple menu | `[widget.apple]` (launcher glyph `brand-apple`) → opens the session panel |
| Bold app name | `[widget.active_window]`, `display = "text_only"`, bold, `empty_label = "Finder"` |
| Wi-Fi / Bluetooth icons only | `peek = true` on `network` and `bluetooth` |
| Spotlight icon + window | `[widget.spotlight]` + `[shell.launcher] layout = "simple"`, `launcher_position = "top_center"` |
| Control Center icon + dropdown | `[widget.control-center]` + `control_center_placement = "floating"`, `top_right` |
| Clock `Sat Dec 5  12:55 PM` | `[widget.clock] format` |
| Dock (glass shelf, genie zoom, dots) | `[dock]` magnification 1.8, radius 22, floating `margin_edge = 8`, `show_dots` |
| Launchpad button | `launcher_position = "start"`, `launcher_icon = "layout-grid"` |
| Cmd+Tab | `[shell.window_switcher] style = "icons"`, `mru = true` |
| Notification banners | `[notification]` top-right, newest on top, no progress bar |
| Volume/brightness HUD | `[osd]` bottom-center, borderless |
| Shut Down dialog | `session_position = "center"`, no shortcut badges |
| Rounded display corners | `[shell.screen_corners]` |
| System colors | `palettes/macOS.json` (systemBlue `#0A84FF`/`#007AFF`, grays, red, green, indigo) |

## Known gaps

- **Blur** only works if your compositor supports `ext-background-effect-v1`;
  otherwise panels stay translucent but unblurred.
- **App name**: Noctalia's `active_window` shows the focused window *title*.
- **Fonts/icons**: SF Pro and Apple's icons are not redistributable. The theme
  uses Inter; install an SF-like icon pack and set it in your GTK/Qt settings.
- **Window chrome** (traffic-light buttons, shadows) belongs to the compositor.
- **Control Center tiles**: the built-in panel is a tabbed layout. The tile grid
  comes from the NoctaliaPanel plugin (`--with-plugin`).
- Not covered: lock-screen widgets, desktop widgets, wallpaper panel, weather
  and calendar services, per-monitor overrides.

## Palette (`palettes/macOS.json`)

Palette format v2, with `dark` and `light` variants and terminal colors.
Select it with `[theme] source = "custom"`, `custom_palette = "macOS"`.

| Role | Dark | Light | Origin |
|---|---|---|---|
| `primary` | `#0A84FF` | `#007AFF` | systemBlue |
| `secondary` | `#5E5CE6` | `#5856D6` | systemIndigo |
| `tertiary` | `#32D74B` | `#28CD41` | systemGreen |
| `error` | `#FF453A` | `#FF3B30` | systemRed |
| `surface` | `#323232` | `#ECECEC` | windowBackgroundColor |
| `surface_container` | `#424242` | `#FFFFFF` | tile: white 8% over window (dark) / controlBackgroundColor (light) |
| `on_surface` | `#FFFFFF` | `#262626` | label color |
| `on_surface_variant` | `#A3A3A3` | `#767676` | secondaryLabelColor over window |
| `outline_variant` | `#464646` | `#D4D4D4` | separatorColor (10% alpha) over window |
| `hover` | `#515151` | `#D9D9D9` | menu-bar highlight over window |

Noctalia palettes are solid colors, so macOS's translucent system colors are
pre-composited over `windowBackgroundColor`. Values come from AppKit dumps taken
on macOS Monterey; Apple notes they can change between releases. Light-mode red
and indigo, the label/secondary-label alphas and the Terminal "Basic" ANSI
colors are from memory, not from a dump. Roles Noctalia derives itself
(`*_container`, `surface_container_high/highest`) follow its own algorithm.
