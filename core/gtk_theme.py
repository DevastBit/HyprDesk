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


def save_noctalia_palette(payload: str) -> Path:
    try:
        data = json.loads(payload)
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid Noctalia palette JSON: {error}") from error

    if not isinstance(data, dict):
        raise ValueError("Noctalia palette must be a JSON object.")

    required = (
        "surface", "surface_container", "on_surface", "on_surface_variant",
        "primary", "on_primary", "outline_variant", "hover", "on_hover", "error",
    )
    palette = {}
    for role in required:
        value = data.get(role)
        if not isinstance(value, str) or not _COLOR_RE.fullmatch(value):
            raise ValueError(f"Invalid or missing Noctalia color role: {role}")
        palette[role] = value

    optional_defaults = {
        "surface_container_low": palette["surface"],
        "surface_container_high": palette["surface_container"],
        "surface_container_highest": palette["surface_container"],
        "primary_container": palette["primary"],
        "on_primary_container": palette["on_primary"],
        "secondary": palette["primary"],
        "on_secondary": palette["on_primary"],
        "tertiary": palette["primary"],
        "on_tertiary": palette["on_primary"],
        "on_error": palette["on_primary"],
        "error_container": palette["error"],
        "on_error_container": palette["on_primary"],
        "shadow": palette["surface"],
    }
    for role, fallback in optional_defaults.items():
        value = data.get(role, fallback)
        palette[role] = value if isinstance(value, str) and _COLOR_RE.fullmatch(value) else fallback

    palette["dark"] = bool(data.get("dark", True))
    _PALETTE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = _PALETTE_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(palette, indent=2) + "\n", encoding="utf-8")
    os.chmod(temporary, 0o600)
    temporary.replace(_PALETTE_PATH)
    return _PALETTE_PATH


def load_noctalia_palette() -> dict | None:
    try:
        palette = json.loads(_PALETTE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None

    roles = (
        "surface", "surface_container", "on_surface", "on_surface_variant",
        "primary", "on_primary", "outline_variant", "hover", "on_hover", "error",
    )
    if any(not isinstance(palette.get(role), str) or not _COLOR_RE.fullmatch(palette[role]) for role in roles):
        return None
    optional_defaults = {
        "surface_container_low": palette["surface"],
        "surface_container_high": palette["surface_container"],
        "surface_container_highest": palette["surface_container"],
        "primary_container": palette["primary"],
        "on_primary_container": palette["on_primary"],
        "secondary": palette["primary"],
        "on_secondary": palette["on_primary"],
        "tertiary": palette["primary"],
        "on_tertiary": palette["on_primary"],
        "on_error": palette["on_primary"],
        "error_container": palette["error"],
        "on_error_container": palette["on_primary"],
        "shadow": palette["surface"],
    }
    for role, fallback in optional_defaults.items():
        value = palette.get(role, fallback)
        palette[role] = value if isinstance(value, str) and _COLOR_RE.fullmatch(value) else fallback
    return palette


def apply_noctalia_theme(Gtk, Gdk) -> bool:
    palette = load_noctalia_palette()
    if palette is None:
        return False

    colors = dict(palette)
    colors.setdefault("surface_container_low", palette["surface"])
    colors.setdefault("surface_container_high", palette["surface_container"])
    colors.setdefault("surface_container_highest", palette["surface_container"])
    colors.setdefault("primary_container", palette["primary"])
    colors.setdefault("on_primary_container", palette["on_primary"])
    colors.setdefault("on_error", palette["on_primary"])
    colors.setdefault("error_container", palette["error"])
    colors.setdefault("on_error_container", palette["on_primary"])
    colors.setdefault("shadow", palette["surface"])
    css = """
    window, dialog {
        background-color: %(surface)s;
        color: %(on_surface)s;
    }
    * {
        color: %(on_surface)s;
    }
    headerbar {
        background-color: %(surface_container)s;
        color: %(on_surface)s;
        border-color: %(outline_variant)s;
        box-shadow: none;
    }
    button {
        background-image: none;
        background-color: %(surface_container_high)s;
        color: %(on_surface)s;
        border: 1px solid %(outline_variant)s;
        border-radius: 10px;
        box-shadow: none;
        padding: 6px 10px;
    }
    button:hover, button:focus, button:checked {
        background-image: none;
        background-color: %(hover)s;
        color: %(on_hover)s;
    }
    button.suggested-action {
        background-image: none;
        background-color: %(primary)s;
        color: %(on_primary)s;
        border-color: %(primary)s;
    }
    button.destructive-action {
        background-image: none;
        background-color: %(error_container)s;
        color: %(on_error_container)s;
        border-color: %(error)s;
    }
    entry, spinbutton, combobox, textview, treeview, list, row,
    notebook, notebook > header, frame, scrolledwindow, viewport {
        background-image: none;
        background-color: %(surface_container)s;
        color: %(on_surface)s;
        border-color: %(outline_variant)s;
    }
    entry, spinbutton, combobox {
        background-color: %(surface_container_high)s;
        border: 1px solid %(outline_variant)s;
        border-radius: 8px;
        padding: 7px 9px;
    }
    list row:hover, treeview.view:hover {
        background-color: %(hover)s;
        color: %(on_hover)s;
    }
    list row:selected, treeview.view:selected, notebook tab:checked {
        background-color: %(primary_container)s;
        color: %(on_primary_container)s;
    }
    label, checkbutton, radiobutton {
        color: %(on_surface)s;
    }
    .hd-muted, .dim-label {
        color: %(on_surface_variant)s;
    }
    .hd-card {
        background-color: %(surface_container)s;
        color: %(on_surface)s;
        border: 1px solid %(outline_variant)s;
        border-radius: 12px;
        padding: 16px;
    }
    .hd-sidebar {
        background-color: %(surface_container_low)s;
        border-right: 1px solid %(outline_variant)s;
    }
    .hd-sidebar list, .hd-sidebar row, .hd-sidebar entry {
        background-color: %(surface_container_low)s;
        color: %(on_surface)s;
    }
    .hd-sidebar row {
        border-radius: 9px;
        padding: 8px 10px;
    }
    .hd-sidebar row:selected {
        background-color: %(hover)s;
        color: %(on_hover)s;
    }
    .hd-sidebar row:selected label, .hd-sidebar row:selected image {
        color: %(on_hover)s;
    }
    .hd-content {
        background-color: %(surface)s;
        color: %(on_surface)s;
    }
    separator {
        background-color: %(outline_variant)s;
    }
    tooltip {
        background-color: %(surface_container_high)s;
        color: %(on_surface)s;
        border: 1px solid %(outline_variant)s;
    }
    selection {
        background-color: %(primary)s;
        color: %(on_primary)s;
    }
    scrollbar slider {
        background-color: %(outline_variant)s;
        border-radius: 8px;
    }
    """ % colors

    provider = Gtk.CssProvider()
    try:
        provider.load_from_data(css.encode("utf-8"))
        screen = Gdk.Screen.get_default()
        if screen is None:
            return False
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        return True
    except Exception:
        return False
