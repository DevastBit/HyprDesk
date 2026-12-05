from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
_ROOT = Path(__file__).resolve().parents[1]
_BUILTIN = _ROOT / "theme"
_DATA = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "hyprdesk"
_THEMES = _DATA / "themes"
_BACKUPS = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "hyprdesk" / "theme-backups"
_CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
_ROLES = (
    "surface", "on_surface", "on_surface_variant", "surface_container",
    "primary", "on_primary", "secondary", "on_secondary", "tertiary",
    "on_tertiary", "error", "on_error", "outline_variant", "hover", "on_hover",
)


class ThemeStudioError(ValueError):
    pass


def _atomic_write(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(data)
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _palette_file(theme_dir: Path) -> Path:
    candidates = sorted((theme_dir / "palettes").glob("*.json"))
    if not candidates:
        raise ThemeStudioError(f"No palette JSON found in {theme_dir}.")
    return candidates[0]


def _read_palette(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ThemeStudioError(f"Cannot read palette JSON: {error}") from error
    if not isinstance(data, dict):
        raise ThemeStudioError("Palette root must be a JSON object.")
    # Palette v2 packages contain independent light/dark variants.
    if isinstance(data.get("dark"), dict) and isinstance(data.get("light"), dict):
        return data
    raise ThemeStudioError("Expected palette v2 with 'dark' and 'light' objects.")


def _theme_dirs() -> dict[str, Path]:
    result = {}
    if _BUILTIN.is_dir():
        for path in sorted(_BUILTIN.iterdir()):
            if path.is_dir() and (path / "palettes").is_dir():
                result[path.name] = path
    if _THEMES.is_dir():
        for path in sorted(_THEMES.iterdir()):
            if path.is_dir() and (path / "palettes").is_dir():
                result[path.name] = path
    return result


def list_themes() -> list[dict]:
    themes = []
    for theme_id, path in _theme_dirs().items():
        manifest = path / "macos-plugin.toml"
        themes.append({
            "id": theme_id,
            "name": "macOS" if theme_id == "macos" else theme_id.replace("-", " ").title(),
            "source": "Built-in" if path.is_relative_to(_BUILTIN) else "User",
            "palette": str(_palette_file(path)),
            "manifest": str(manifest) if manifest.is_file() else "",
        })
    return themes


def load_theme_palette(theme_id: str, mode: str = "dark") -> dict:
    if mode not in ("dark", "light"):
        raise ThemeStudioError("Appearance mode must be 'dark' or 'light'.")
    path = _theme_dirs().get(theme_id)
    if path is None:
        raise ThemeStudioError(f"Unknown theme: {theme_id}")
    data = _read_palette(_palette_file(path))
    palette = data[mode]
    if not isinstance(palette, dict):
        raise ThemeStudioError(f"Palette variant '{mode}' must be an object.")
    for role in _ROLES:
        if not isinstance(palette.get(role), str) or not _COLOR.fullmatch(palette[role]):
            raise ThemeStudioError(f"Invalid or missing color role: {mode}.{role}")
    return palette


def save_theme_palette(theme_id: str, mode: str, source: str) -> Path:
    if mode not in ("dark", "light"):
        raise ThemeStudioError("Appearance mode must be 'dark' or 'light'.")
    path = _theme_dirs().get(theme_id)
    if path is None:
        raise ThemeStudioError(f"Unknown theme: {theme_id}")
    try:
        data = json.loads(source)
    except json.JSONDecodeError as error:
        raise ThemeStudioError(f"Invalid JSON: {error}") from error
    if not isinstance(data, dict):
        raise ThemeStudioError("Palette editor expects a JSON object.")
    for role in _ROLES:
        if not isinstance(data.get(role), str) or not _COLOR.fullmatch(data[role]):
            raise ThemeStudioError(f"'{role}' must be a six-digit hex color such as #0A84FF.")
    palette_path = _palette_file(path)
    package = _read_palette(palette_path)
    package[mode].update(data)
    # Built-in packages are immutable; edits become a user-owned copy.
    if path.is_relative_to(_BUILTIN):
        target = _THEMES / theme_id
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(path, target)
        palette_path = _palette_file(target)
    else:
        palette_path = _palette_file(path)
    _backup(palette_path)
    _atomic_write(palette_path, json.dumps(package, indent=2, ensure_ascii=False) + "\n")
    return palette_path


def _backup(path: Path) -> Path | None:
    if not path.exists():
        return None
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target = _BACKUPS / stamp / path.relative_to(Path.home()) if path.is_relative_to(Path.home()) else _BACKUPS / stamp / path.name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, target)
    return target


def _gtk_css(palette: dict) -> str:
    c = {key: palette[key] for key in _ROLES}
    return """/* Generated by HyprDesk Theme Studio. Edit the theme palette, not this file. */
@define-color theme_bg %(surface)s;
@define-color theme_fg %(on_surface)s;
@define-color theme_base %(surface_container)s;
@define-color theme_text %(on_surface)s;
@define-color theme_selected_bg_color %(primary)s;
@define-color theme_selected_fg_color %(on_primary)s;
@define-color theme_unfocused_bg_color %(surface)s;
@define-color theme_unfocused_fg_color %(on_surface_variant)s;
* { color: %(on_surface)s; caret-color: %(primary)s; }
window, dialog, popover, menu, .background { background-color: %(surface)s; color: %(on_surface)s; }
headerbar, toolbar, .sidebar, .view, list, row, notebook, frame { background-color: %(surface_container)s; color: %(on_surface)s; }
button, entry, spinbutton, combobox, textview, treeview {
  background-color: %(surface_container)s; color: %(on_surface)s;
  border: 1px solid %(outline_variant)s; border-radius: 8px;
}
button:hover, row:hover, menuitem:hover { background-color: %(hover)s; color: %(on_hover)s; }
button:checked, row:selected, treeview.view:selected, entry selection, textview selection {
  background-color: %(primary)s; color: %(on_primary)s;
}
button.suggested-action { background-color: %(primary)s; color: %(on_primary)s; }
*:disabled { color: %(on_surface_variant)s; }
""" % c


def apply_theme(theme_id: str, mode: str = "dark") -> dict:
    palette = load_theme_palette(theme_id, mode)
    css = _gtk_css(palette)
    targets = [
        _CONFIG / "gtk-3.0" / "gtk.css",
        _CONFIG / "gtk-4.0" / "gtk.css",
    ]
    written = []
    for target in targets:
        if target.exists():
            _backup(target)
        _atomic_write(target, css)
        written.append(str(target))
    state = _DATA / "active-theme.json"
    _atomic_write(state, json.dumps({"theme": theme_id, "mode": mode}, indent=2) + "\n")
    return {"theme": theme_id, "mode": mode, "files": written, "state": str(state)}


def active_theme() -> dict:
    path = _DATA / "active-theme.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("theme") in _theme_dirs() and data.get("mode") in ("dark", "light"):
            return data
    except (OSError, json.JSONDecodeError, AttributeError):
        pass
    return {"theme": "macos" if "macos" in _theme_dirs() else "", "mode": "dark"}
