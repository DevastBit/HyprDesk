from __future__ import annotations

import json
import os
import re
from pathlib import Path

_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_CACHE_HOME = Path(
    os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")
).expanduser()
_PALETTE_PATH = _CACHE_HOME / "hyprdesk" / "noctalia-palette.json"

# These are Noctalia's public ColorRole names. The shell plugin supplies the
# resolved values; the defaults below only keep controls legible before the
# first successful synchronization.
_REQUIRED_ROLES = (
    "surface", "on_surface", "on_surface_variant", "surface_container",
    "primary", "on_primary", "outline_variant", "hover", "on_hover", "error",
)
_OPTIONAL_ROLES = (
    "surface_container_low", "surface_container_high", "surface_container_highest",
    "primary_container", "on_primary_container",
    "secondary", "on_secondary", "secondary_container", "on_secondary_container",
    "tertiary", "on_tertiary", "tertiary_container", "on_tertiary_container",
    "on_error", "error_container", "on_error_container", "shadow", "scrim",
)
_FALLBACKS = {
    "surface_container_low": "surface",
    "surface_container_high": "surface_container",
    "surface_container_highest": "surface_container_high",
    "primary_container": "primary",
    "on_primary_container": "on_primary",
    "secondary": "primary",
    "on_secondary": "on_primary",
    "secondary_container": "surface_container_high",
    "on_secondary_container": "on_surface",
    "tertiary": "primary",
    "on_tertiary": "on_primary",
    "tertiary_container": "surface_container_high",
    "on_tertiary_container": "on_surface",
    "on_error": "on_primary",
    "error_container": "error",
    "on_error_container": "on_primary",
    "shadow": "surface",
    "scrim": "surface",
}
_STYLE_PROVIDER = None
_STYLE_SCREEN = None

_DEFAULT_PALETTE = {
    "surface": "#202127",
    "on_surface": "#e6e1e9",
    "on_surface_variant": "#c8c3cc",
    "surface_container": "#2b2930",
    "primary": "#d0bcff",
    "on_primary": "#381e72",
    "outline_variant": "#49454f",
    "hover": "#403b49",
    "on_hover": "#f1eaff",
    "error": "#f2b8b5",
    "dark": True,
}


def _normalize_palette(data: dict) -> dict:
    palette = {}
    for role in _REQUIRED_ROLES:
        value = data.get(role)
        if not isinstance(value, str) or not _COLOR_RE.fullmatch(value):
            raise ValueError(f"Invalid or missing Noctalia color role: {role}")
        palette[role] = value

    for role in _OPTIONAL_ROLES:
        value = data.get(role)
        if not isinstance(value, str) or not _COLOR_RE.fullmatch(value):
            fallback_role = _FALLBACKS[role]
            value = palette.get(fallback_role, _DEFAULT_PALETTE.get(fallback_role))
        palette[role] = value

    palette["dark"] = bool(data.get("dark", True))
    return palette


def save_noctalia_palette(payload: str) -> Path:
    try:
        data = json.loads(payload)
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid Noctalia palette JSON: {error}") from error
    if not isinstance(data, dict):
        raise ValueError("Noctalia palette must be a JSON object.")
    palette = _normalize_palette(data)
    _PALETTE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = _PALETTE_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(palette, indent=2) + "\n", encoding="utf-8")
    os.chmod(temporary, 0o600)
    temporary.replace(_PALETTE_PATH)
    return _PALETTE_PATH


def load_noctalia_palette() -> dict | None:
    try:
        data = json.loads(_PALETTE_PATH.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return None
        return _normalize_palette(data)
    except (OSError, json.JSONDecodeError, ValueError):
        return None



def _active_hyprdesk_palette() -> dict | None:
    """Prefer the explicitly applied Theme Studio palette for HyprDesk's own windows."""
    data_home = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    state = data_home / "hyprdesk" / "active-theme.json"
    try:
        active = json.loads(state.read_text(encoding="utf-8"))
        theme_id, mode = active.get("theme"), active.get("mode")
        if mode not in ("dark", "light") or not isinstance(theme_id, str):
            return None
        roots = [
            data_home / "hyprdesk" / "themes" / theme_id,
            Path(__file__).resolve().parents[1] / "theme" / theme_id,
        ]
        for root in roots:
            palettes = sorted((root / "palettes").glob("*.json"))
            if not palettes:
                continue
            package = json.loads(palettes[0].read_text(encoding="utf-8"))
            palette = package.get(mode)
            if isinstance(palette, dict):
                return _normalize_palette({**palette, "dark": mode == "dark"})
    except (OSError, ValueError, TypeError, AttributeError):
        return None
    return None

def apply_noctalia_theme(Gtk, Gdk) -> bool:
    global _STYLE_PROVIDER, _STYLE_SCREEN
    palette = _active_hyprdesk_palette() or load_noctalia_palette()
    # Never let a missing bridge file expose GTK's white Adwaita list, menu,
    # tree, or input surfaces. This emergency palette is replaced as soon as
    # the Noctalia plugin sends its actual roles.
    if palette is None:
        palette = dict(_DEFAULT_PALETTE)
        palette = _normalize_palette(palette)

    colors = dict(palette)
    css = """
    /* Global surfaces and text */
    window, dialog, messagedialog, assistant {
        background-color: %(surface)s;
        color: %(on_surface)s;
    }
    window#hyprdesk-settings {
        background-color: %(surface)s;
        border: 1px solid %(outline_variant)s;
        border-radius: 16px;
    }
    #hyprdesk-settings .hd-root {
        border-radius: 16px;
        background-color: %(surface)s;
    }
    #hd-navigation-scroll, #hd-page-scroll,
    #hd-navigation-scroll viewport, #hd-page-scroll viewport {
        background-color: transparent;
        border: 0;
    }
    #hd-navigation-scroll scrollbar,
    #hd-page-scroll scrollbar {
        background-color: transparent;
    }
    * { color: %(on_surface)s; }
    .hd-root, .hd-content, .hd-page, stack, stack > * {
        background-color: %(surface)s;
        color: %(on_surface)s;
    }
    .hd-sidebar {
        background-color: %(surface_container_low)s;
        color: %(on_surface)s;
        border-right: 1px solid %(outline_variant)s;
        border-top-left-radius: 16px;
        border-bottom-left-radius: 16px;
    }
    .hd-window-controls { padding: 2px 0 8px 2px; }
    .hd-window-controls button {
        min-width: 12px;
        min-height: 12px;
        padding: 0;
        border: 0;
        border-radius: 999px;
        box-shadow: inset 0 0 0 1px alpha(#000000, 0.16);
    }
    .hd-window-controls button:hover { border: 0; }
    .hd-window-controls .hd-close { background-color: #ff5f57; }
    .hd-window-controls .hd-minimize { background-color: #febc2e; }
    .hd-window-controls .hd-zoom { background-color: #28c840; }
    .hd-window-controls button:active { opacity: 0.72; }
    .hd-sidebar #hd-search {
        border-radius: 999px;
        padding: 7px 12px;
        background-color: %(surface_container)s;
    }
    .hd-sidebar list, .hd-sidebar #hd-navigation {
        background-color: %(surface_container_low)s;
        color: %(on_surface)s;
        border: 0;
    }
    .hd-sidebar list > row, .hd-sidebar #hd-navigation > row,
    .hd-sidebar .hd-nav {
        background-color: %(surface_container_low)s;
        color: %(on_surface)s;
        border: 0;
        border-radius: 8px;
        padding: 8px 10px;
        margin: 1px 0;
    }
    .hd-sidebar list > row:hover, .hd-sidebar #hd-navigation > row:hover,
    .hd-sidebar .hd-nav:hover {
        background-color: %(hover)s;
        color: %(on_hover)s;
    }
    .hd-sidebar list > row:selected, .hd-sidebar #hd-navigation > row:selected,
    .hd-sidebar .hd-nav:selected {
        background-color: %(primary_container)s;
        color: %(on_primary_container)s;
    }
    .hd-sidebar row:selected label, .hd-sidebar row:selected image,
    .hd-sidebar .hd-nav:selected label, .hd-sidebar .hd-nav:selected image {
        color: %(on_primary_container)s;
    }
    .hd-content { background-color: %(surface)s; }
    .hd-muted, .dim-label { color: %(on_surface_variant)s; }
    .hd-page-title {
        color: %(on_surface)s;
        font-family: "SF Pro Display", "Inter", "Cantarell", sans-serif;
        font-size: 26px;
        font-weight: 700;
        padding: 2px 0 5px 0;
    }
    .hd-sidebar label { font-family: "SF Pro Text", "Inter", "Cantarell", sans-serif; }
    .hd-section { color: %(on_surface)s; font-size: 14px; font-weight: 700; }
    .hd-card {
        background-color: %(surface_container)s;
        color: %(on_surface)s;
        border: 1px solid %(outline_variant)s;
        border-radius: 12px;
        padding: 14px;
    }
    .hd-metric { font-size: 24px; font-weight: 700; }

    /* Netdata-inspired live telemetry dashboard */
    .hd-monitor-title {
        font-size: 17px;
        font-weight: 800;
        letter-spacing: 1.2px;
    }
    .hd-live {
        color: #55d69b;
        font-size: 10px;
        font-weight: 800;
        letter-spacing: 1px;
        padding: 5px 9px;
        background-color: alpha(#55d69b, 0.10);
        border: 1px solid alpha(#55d69b, 0.30);
        border-radius: 5px;
    }
    .hd-monitor-tile {
        background-color: %(surface_container_low)s;
        border: 1px solid %(outline_variant)s;
        border-radius: 7px;
    }
    .hd-monitor-tile:hover {
        background-color: %(surface_container_high)s;
        border-color: %(primary)s;
    }
    .hd-monitor-selected {
        background-color: %(surface_container_high)s;
        border: 1px solid %(primary)s;
    }
    .hd-monitor-label {
        color: %(on_surface_variant)s;
        font-size: 9px;
        font-weight: 800;
        letter-spacing: 0.7px;
    }
    .hd-monitor-value {
        color: %(on_surface)s;
        font-size: 23px;
        font-weight: 800;
        font-family: "Inter", "Cantarell", sans-serif;
    }
    .hd-monitor-summary {
        color: %(on_surface_variant)s;
        font-size: 10px;
        font-weight: 500;
    }
    .hd-monitor-detail {
        background-color: %(surface_container_low)s;
        border: 1px solid %(outline_variant)s;
        border-radius: 7px;
    }
    .hd-monitor-detail-title {
        color: %(on_surface)s;
        font-size: 12px;
        font-weight: 800;
        letter-spacing: 0.9px;
    }
    .hd-monitor-marker-cpu { color: #59c995; }
    .hd-monitor-marker-memory { color: #e0b84d; }
    .hd-monitor-marker-gpu { color: #9b8cf5; }
    .hd-monitor-marker-temperature { color: #f47a5d; }
    .hd-monitor-marker-network { color: #55b8e5; }
    .hd-monitor-marker-network-tx { color: #54cdb8; }
    .hd-monitor-marker-disk-read { color: #bf9be6; }
    .hd-monitor-marker-disk-write { color: #eaa15c; }
    .hd-root.hd-compact .hd-card { padding: 10px; }
    .hd-root.hd-compact .hd-metric { font-size: 20px; }
    .hd-root.hd-compact .hd-nav { padding: 5px 8px; }

    /* Buttons, including flat icon buttons and action buttons */
    button {
        background-image: none;
        background-color: %(surface_container_high)s;
        color: %(on_surface)s;
        border: 1px solid %(outline_variant)s;
        border-radius: 9px;
        box-shadow: none;
        text-shadow: none;
        padding: 7px 11px;
        min-height: 18px;
    }
    button:hover, button:focus, button:checked, button:active,
    button.flat:hover, modelbutton:hover {
        background-image: none;
        background-color: %(hover)s;
        color: %(on_hover)s;
        border-color: %(outline_variant)s;
    }
    button:disabled { color: %(on_surface_variant)s; }
    button.suggested-action, button.suggested-action:hover {
        background-color: %(primary)s;
        color: %(on_primary)s;
        border-color: %(primary)s;
    }
    button.destructive-action, button.destructive-action:hover {
        background-color: %(error_container)s;
        color: %(on_error_container)s;
        border-color: %(error)s;
    }
    button.flat { background-color: transparent; border-color: transparent; }

    /* Lists, rows, menus, popovers and context menus */
    list, list.view, list > row, row, .view {
        background-color: %(surface_container)s;
        color: %(on_surface)s;
    }
    list > row:hover, row:hover, .view:hover {
        background-color: %(hover)s;
        color: %(on_hover)s;
    }
    list > row:selected, row:selected, .view:selected {
        background-color: %(primary_container)s;
        color: %(on_primary_container)s;
    }
    menu, menu menuitem, menuitem, popover, popover.background,
    .context-menu, modelbutton, messagedialog box {
        background-color: %(surface_container_high)s;
        color: %(on_surface)s;
        border-color: %(outline_variant)s;
    }
    menu menuitem:hover, menuitem:hover, modelbutton:hover {
        background-color: %(hover)s;
        color: %(on_hover)s;
    }
    popover contents { background-color: %(surface_container_high)s; color: %(on_surface)s; }

    /* Inputs and editable content */
    entry, entry text, searchentry, spinbutton, combobox,
    combobox button, combobox window, textview, textview text,
    treeview, treeview.view, .view, calendar {
        background-image: none;
        background-color: %(surface_container_high)s;
        color: %(on_surface)s;
        border-color: %(outline_variant)s;
        caret-color: %(primary)s;
    }
    entry, searchentry, spinbutton, combobox {
        border: 1px solid %(outline_variant)s;
        border-radius: 8px;
        padding: 7px 9px;
    }
    entry:focus, searchentry:focus, spinbutton:focus, textview:focus {
        border-color: %(primary)s;
    }
    entry selection, textview selection, treeview.view:selected {
        background-color: %(primary)s;
        color: %(on_primary)s;
    }
    entry image, searchentry image, button image { color: inherit; }
    label { color: %(on_surface)s; }
    checkbutton, radiobutton { color: %(on_surface)s; }
    check, radio { background-color: %(surface_container_high)s; border-color: %(outline_variant)s; }
    check:checked, radio:checked { background-color: %(primary)s; color: %(on_primary)s; }

    /* Switches, sliders and progress */
    switch { background-color: %(outline_variant)s; border: 1px solid %(outline_variant)s; }
    switch:checked { background-color: %(primary)s; border-color: %(primary)s; }
    switch slider { background-color: %(surface_container_highest)s; border: 1px solid %(outline_variant)s; }
    scale trough, progressbar trough { background-color: %(surface_container_high)s; border-radius: 8px; }
    scale highlight, progressbar progress { background-color: %(primary)s; border-radius: 8px; }
    scale slider { background-color: %(primary)s; border: 1px solid %(outline_variant)s; }
    levelbar trough { background-color: %(surface_container_high)s; }
    levelbar block.filled { background-color: %(primary)s; }

    /* Tables, tabs, separators, scrollbars, tooltips and status surfaces */
    treeview header button, treeview header button:hover {
        background-color: %(surface_container_high)s;
        color: %(on_surface)s;
        border-color: %(outline_variant)s;
        border-radius: 0;
    }
    notebook, notebook > header, notebook > header > tabs, notebook tab {
        background-color: %(surface_container)s;
        color: %(on_surface_variant)s;
        border-color: %(outline_variant)s;
    }
    notebook tab:checked {
        background-color: %(primary_container)s;
        color: %(on_primary_container)s;
    }
    frame, frame > border, scrolledwindow, viewport, infobar {
        background-color: %(surface)s;
        color: %(on_surface)s;
        border-color: %(outline_variant)s;
    }
    separator { background-color: %(outline_variant)s; min-width: 1px; min-height: 1px; }
    scrollbar trough { background-color: %(surface)s; }
    scrollbar slider { background-color: %(outline_variant)s; border-radius: 8px; min-width: 8px; min-height: 8px; }
    scrollbar slider:hover { background-color: %(on_surface_variant)s; }
    tooltip, tooltip.background {
        background-color: %(surface_container_highest)s;
        color: %(on_surface)s;
        border: 1px solid %(outline_variant)s;
        border-radius: 8px;
    }
    """ % colors

    try:
        screen = Gdk.Screen.get_default()
        if screen is None:
            return False
        if _STYLE_PROVIDER is None or _STYLE_SCREEN is not screen:
            _STYLE_PROVIDER = Gtk.CssProvider()
            _STYLE_SCREEN = screen
            Gtk.StyleContext.add_provider_for_screen(
                screen, _STYLE_PROVIDER, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1
            )
        _STYLE_PROVIDER.load_from_data(css.encode("utf-8"))
        return True
    except Exception as error:
        print(f"HyprDesk: could not apply Noctalia palette: {error}", file=__import__("sys").stderr)
        return False


def watch_noctalia_theme(Gtk, Gdk, GLib, interval_ms: int = 1000) -> int:
    """Reload the GTK palette when the Noctalia plugin updates its cache."""
    try:
        stat = _PALETTE_PATH.stat()
        last_signature = (stat.st_mtime_ns, stat.st_size)
    except OSError:
        last_signature = None

    def refresh_if_changed():
        nonlocal last_signature
        try:
            stat = _PALETTE_PATH.stat()
            signature = (stat.st_mtime_ns, stat.st_size)
        except OSError:
            signature = None
        if signature != last_signature:
            last_signature = signature
            apply_noctalia_theme(Gtk, Gdk)
        return True

    return GLib.timeout_add(interval_ms, refresh_if_changed)
