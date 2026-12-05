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
    return palette


def apply_noctalia_theme(Gtk, Gdk) -> bool:
    palette = load_noctalia_palette()
    if palette is None:
        return False

    css = """
    window, dialog {
        background-color: %(surface)s;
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
        background-color: %(surface_container)s;
        color: %(on_surface)s;
        border: 1px solid %(outline_variant)s;
        border-radius: 10px;
        box-shadow: none;
        padding: 6px 10px;
    }
    button:hover, button:focus {
        background-color: %(hover)s;
        color: %(on_hover)s;
    }
    button:checked, button.suggested-action {
        background-image: none;
        background-color: %(primary)s;
        color: %(on_primary)s;
    }
    button.destructive-action {
        background-image: none;
        background-color: %(error)s;
        color: %(on_primary)s;
    }
    entry, textview, treeview, list, notebook, frame {
        background-color: %(surface_container)s;
        color: %(on_surface)s;
        border-color: %(outline_variant)s;
    }
    label, checkbutton, radiobutton {
        color: %(on_surface)s;
    }
    tooltip {
        background-color: %(surface_container)s;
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
    """ % palette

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
