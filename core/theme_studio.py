from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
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
        metadata_path = path / "theme.json"
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.is_file() else {}
        except (OSError, json.JSONDecodeError):
            metadata = {}
        themes.append({
            "id": theme_id,
            "name": str(metadata.get("name") or ("macOS" if theme_id == "macos" else theme_id.replace("-", " ").title())),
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



_THEME_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{1,47}$")
_THEME_EXTENSIONS = {".json", ".toml", ".css"}
_MAX_THEME_FILE = 1024 * 1024


def _safe_theme_id(theme_id: str) -> str:
    value = str(theme_id or "").strip().lower().replace(" ", "-")
    if not _THEME_ID.fullmatch(value):
        raise ThemeStudioError("Theme ID must be 2–48 characters: lowercase letters, numbers, '-' or '_'.")
    return value


def _user_theme_dir(theme_id: str) -> Path:
    target = (_THEMES / _safe_theme_id(theme_id)).resolve()
    if target.parent != _THEMES.resolve():
        raise ThemeStudioError("Invalid theme destination.")
    return target


def create_theme(name: str, theme_id: str | None = None, base_theme: str = "macos") -> str:
    """Create an editable user theme, seeded with a complete working package."""
    clean_name = " ".join(str(name or "").split())
    if not clean_name or len(clean_name) > 64:
        raise ThemeStudioError("Enter a theme name between 1 and 64 characters.")
    candidate = theme_id or re.sub(r"[^a-z0-9_-]+", "-", clean_name.lower()).strip("-")
    new_id = _safe_theme_id(candidate)
    target = _user_theme_dir(new_id)
    if target.exists() or new_id in _theme_dirs():
        raise ThemeStudioError(f"Theme '{new_id}' already exists.")
    source = _theme_dirs().get(base_theme)
    if source is None:
        raise ThemeStudioError(f"Base theme '{base_theme}' was not found.")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target)
    _atomic_write(target / "theme.json", json.dumps({"id": new_id, "name": clean_name, "version": 1}, indent=2) + "\n")
    return new_id


def duplicate_theme(theme_id: str, name: str | None = None, theme_id_new: str | None = None) -> str:
    source = _theme_dirs().get(theme_id)
    if source is None:
        raise ThemeStudioError(f"Unknown theme: {theme_id}")
    new_name = " ".join(str(name or f"{theme_id.replace('-', ' ').title()} Copy").split())
    candidate = theme_id_new or re.sub(r"[^a-z0-9_-]+", "-", new_name.lower()).strip("-")
    new_id = _safe_theme_id(candidate)
    target = _user_theme_dir(new_id)
    if target.exists() or new_id in _theme_dirs():
        raise ThemeStudioError(f"Theme '{new_id}' already exists.")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target)
    _atomic_write(target / "theme.json", json.dumps({"id": new_id, "name": new_name, "version": 1}, indent=2) + "\n")
    return new_id


def list_theme_files(theme_id: str) -> list[str]:
    theme_dir = _theme_dirs().get(theme_id)
    if theme_dir is None:
        raise ThemeStudioError(f"Unknown theme: {theme_id}")
    return sorted(
        path.relative_to(theme_dir).as_posix()
        for path in theme_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in _THEME_EXTENSIONS and not path.is_symlink()
    )


def _resolve_theme_file(theme_id: str, relative_path: str) -> tuple[Path, Path]:
    theme_dir = _theme_dirs().get(theme_id)
    if theme_dir is None:
        raise ThemeStudioError(f"Unknown theme: {theme_id}")
    relative = Path(str(relative_path or ""))
    if relative.is_absolute() or not relative.parts or any(part in ("", ".", "..") for part in relative.parts):
        raise ThemeStudioError("Invalid theme file path.")
    if relative.suffix.lower() not in _THEME_EXTENSIONS:
        raise ThemeStudioError("Only JSON, TOML and CSS theme files can be edited.")
    root = theme_dir.resolve()
    candidate = (theme_dir / relative).resolve()
    if not candidate.is_relative_to(root) or not candidate.is_file():
        raise ThemeStudioError("Theme file path escapes the selected theme or does not exist.")
    return theme_dir, candidate


def read_theme_file(theme_id: str, relative_path: str) -> str:
    _theme_dir, path = _resolve_theme_file(theme_id, relative_path)
    if path.stat().st_size > _MAX_THEME_FILE:
        raise ThemeStudioError("Theme file is larger than the 1 MiB editor limit.")
    return path.read_text(encoding="utf-8")


def _validate_theme_source(path: Path, source: str) -> None:
    if len(source.encode("utf-8")) > _MAX_THEME_FILE:
        raise ThemeStudioError("Theme files are limited to 1 MiB.")
    if path.suffix.lower() == ".json":
        try:
            json.loads(source)
        except json.JSONDecodeError as error:
            raise ThemeStudioError(f"Invalid JSON: {error}") from error
    elif path.suffix.lower() == ".toml":
        try:
            import tomllib
            tomllib.loads(source)
        except (ValueError, ImportError) as error:
            raise ThemeStudioError(f"Invalid TOML: {error}") from error
    elif path.suffix.lower() == ".css":
        depth = 0
        quote = None
        escaped = False
        for char in source:
            if quote:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == quote:
                    quote = None
                continue
            if char in ("'", '"'):
                quote = char
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth < 0:
                    raise ThemeStudioError("CSS has an unmatched closing brace.")
        if depth != 0 or quote:
            raise ThemeStudioError("CSS has unbalanced braces or quotes.")


def save_theme_file(theme_id: str, relative_path: str, source: str) -> Path:
    theme_dir, path = _resolve_theme_file(theme_id, relative_path)
    _validate_theme_source(path, source)
    if theme_dir.is_relative_to(_BUILTIN):
        target_dir = _user_theme_dir(theme_id)
        if not target_dir.exists():
            target_dir.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(theme_dir, target_dir)
        path = target_dir / Path(relative_path)
    _backup(path)
    _atomic_write(path, source)
    return path


def _gtk_css(palette: dict) -> str:
    c = {key: palette[key] for key in _ROLES}
    return """/* Generated by HyprDesk Theme Studio. Edit the theme palette, not this file. */
@define-color theme_bg %(surface)s;
@define-color theme_fg %(on_surface)s;
@define-color theme_base %(surface_container)s;
@define-color theme_text %(on_surface)s;
@define-color theme_selected_bg_color %(primary)s;
@define-color theme_selected_fg_color %(on_primary)s;
@define-color accent_color %(primary)s;
@define-color accent_bg_color %(primary)s;
@define-color accent_fg_color %(on_primary)s;
@define-color window_bg_color %(surface)s;
@define-color window_fg_color %(on_surface)s;
@define-color view_bg_color %(surface_container)s;
@define-color view_fg_color %(on_surface)s;
@define-color headerbar_bg_color %(surface_container)s;
@define-color headerbar_fg_color %(on_surface)s;
@define-color card_bg_color %(surface_container)s;
@define-color card_fg_color %(on_surface)s;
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



def _system_options(theme_id: str) -> dict:
    defaults = {"font_family": "Inter", "font_size": 10, "icon_theme": "",
                 "cursor_theme": "", "cursor_size": 24, "qt_platform_theme": "qt5ct:qt6ct",
                 "border_size": 2, "rounding": 12}
    path = _theme_dirs()[theme_id] / "system.toml"
    if not path.is_file():
        return defaults
    try:
        import tomllib
        parsed = tomllib.loads(path.read_text(encoding="utf-8"))
        appearance = parsed.get("appearance", {})
        qt = parsed.get("qt", {})
        hyprland = parsed.get("hyprland", {})
        values = {
            "font_family": appearance.get("font_family", defaults["font_family"]),
            "font_size": appearance.get("font_size", defaults["font_size"]),
            "icon_theme": appearance.get("icon_theme", defaults["icon_theme"]),
            "cursor_theme": appearance.get("cursor_theme", defaults["cursor_theme"]),
            "cursor_size": appearance.get("cursor_size", defaults["cursor_size"]),
            "qt_platform_theme": qt.get("platform_theme", defaults["qt_platform_theme"]),
            "border_size": hyprland.get("border_size", defaults["border_size"]),
            "rounding": hyprland.get("rounding", defaults["rounding"]),
        }
        for key in ("font_size", "cursor_size", "border_size", "rounding"):
            if isinstance(values[key], bool) or not isinstance(values[key], int):
                raise ThemeStudioError(f"system.toml {key} must be an integer.")
        values["font_size"] = max(6, min(48, values["font_size"]))
        values["cursor_size"] = max(8, min(128, values["cursor_size"]))
        values["border_size"] = max(0, min(20, values["border_size"]))
        values["rounding"] = max(0, min(100, values["rounding"]))
        for key in ("font_family", "icon_theme", "cursor_theme"):
            if not isinstance(values[key], str) or len(values[key]) > 128 or any(c in values[key] for c in "\r\n\x00"):
                raise ThemeStudioError(f"Invalid {key} in system.toml.")
        if values["qt_platform_theme"] not in ("", "qt5ct", "qt6ct", "qt5ct:qt6ct"):
            raise ThemeStudioError("qt.platform_theme must be empty, qt5ct, qt6ct or qt5ct:qt6ct.")
        return values
    except (OSError, ValueError, TypeError) as error:
        if isinstance(error, ThemeStudioError):
            raise
        raise ThemeStudioError(f"Cannot read system.toml: {error}") from error


def _update_ini(path: Path, group: str, values: dict[str, str]) -> None:
    """Update named INI keys without discarding unrelated user settings."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    except OSError as error:
        raise ThemeStudioError(f"Cannot read {path}: {error}") from error
    header = f"[{group}]"
    start = next((i for i, line in enumerate(lines) if line.strip() == header), None)
    if start is None:
        if lines and lines[-1].strip():
            lines.append("")
        lines.append(header)
        start, end = len(lines) - 1, len(lines)
    else:
        end = next((i for i in range(start + 1, len(lines))
                    if lines[i].lstrip().startswith("[") and lines[i].rstrip().endswith("]")), len(lines))
    pending = dict(values)
    for index in range(start + 1, end):
        match = re.match(r"^(\s*)([^=;#]+?)(\s*=\s*)(.*)$", lines[index])
        if match and match.group(2).strip() in pending:
            key = match.group(2).strip()
            lines[index] = f"{match.group(1)}{key}{match.group(3)}{pending.pop(key)}"
    if pending:
        lines[end:end] = [f"{key}={value}" for key, value in pending.items()]
    if path.exists():
        _backup(path)
    _atomic_write(path, "\n".join(lines).rstrip() + "\n")


def _qt_color_scheme(palette: dict) -> str:
    c = palette
    active = [
        c["on_surface"], c["surface_container"], c.get("surface_container_high", c["surface_container"]),
        c.get("surface_container_high", c["surface_container"]), c["surface"], c["outline_variant"],
        c["on_surface"], c["on_primary"], c["on_surface"], c["surface_container"],
        c["surface"], c.get("shadow", c["surface"]), c["primary"], c["on_primary"],
        c["primary"], c.get("tertiary", c["primary"]),
        c.get("surface_container_low", c["surface_container"]), c["surface"],
        c.get("surface_container_high", c["surface_container"]), c["on_surface"],
        c["on_surface_variant"], c["primary"],
    ]
    inactive, disabled = list(active), list(active)
    disabled[0] = disabled[6] = disabled[8] = c["on_surface_variant"]
    disabled[12], disabled[13] = c["outline_variant"], c["surface"]
    return ("# Generated by HyprDesk Theme Studio\n[ColorScheme]\n"
            "active_colors=" + ";".join(active) + "\n"
            "inactive_colors=" + ";".join(inactive) + "\n"
            "disabled_colors=" + ";".join(disabled) + "\n")


def _apply_hyprland_theme(options: dict, palette: dict) -> str:
    if not _HYPRLAND_CONFIG.is_file():
        return "Hyprland config not found; compositor colors were not changed."
    active, inactive = palette["primary"].lstrip("#"), palette["outline_variant"].lstrip("#")
    block = [
        "-- HYPRDESK THEME BEGIN", "hl.config({", "  general = {",
        f'    border_size = {options["border_size"]},',
        f'    col = {{ active_border = "rgb({active})", inactive_border = "rgb({inactive})" }},',
        "  },", f'  decoration = {{ rounding = {options["rounding"]} }},', "})",
    ]
    if options["cursor_theme"]:
        value = options["cursor_theme"].replace("\\", "\\\\").replace('"', '\\"')
        block.extend((f'hl.env("XCURSOR_THEME", "{value}")', f'hl.env("HYPRCURSOR_THEME", "{value}")'))
    block.append(f'hl.env("XCURSOR_SIZE", "{options["cursor_size"]}")')
    if options["qt_platform_theme"]:
        block.append(f'hl.env("QT_QPA_PLATFORMTHEME", "{options["qt_platform_theme"]}")')
    block.append("-- HYPRDESK THEME END")
    original = _HYPRLAND_CONFIG.read_text(encoding="utf-8")
    begin, end = "-- HYPRDESK THEME BEGIN", "-- HYPRDESK THEME END"
    if begin in original and end in original:
        before, rest = original.split(begin, 1)
        _old, after = rest.split(end, 1)
        updated = before + "\n".join(block) + after
    else:
        updated = original.rstrip() + "\n\n" + "\n".join(block) + "\n"
    if updated != original:
        _backup(_HYPRLAND_CONFIG)
        _atomic_write(_HYPRLAND_CONFIG, updated)
        if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
            try:
                subprocess.run(["hyprctl", "reload"], capture_output=True, text=True, timeout=8, check=True)
                check = subprocess.run(["hyprctl", "configerrors"], capture_output=True, text=True, timeout=8)
                errors = (check.stdout + check.stderr).strip()
                if check.returncode or (errors and "no errors" not in errors.casefold()
                                        and "no config errors" not in errors.casefold()):
                    raise ThemeStudioError(errors or "Hyprland rejected the theme.")
            except Exception as error:
                _atomic_write(_HYPRLAND_CONFIG, original)
                try:
                    subprocess.run(["hyprctl", "reload"], capture_output=True, text=True, timeout=8)
                except (OSError, subprocess.TimeoutExpired):
                    pass
                raise ThemeStudioError(f"Hyprland theme update rolled back: {error}") from error
    return "Hyprland borders, rounding and session cursor settings updated."


def _apply_toolkit_settings(options: dict, mode: str, palette: dict) -> list[str]:
    written = []
    gtk_values = {
        "gtk-font-name": f'{options["font_family"]} {options["font_size"]}',
        "gtk-application-prefer-dark-theme": "true" if mode == "dark" else "false",
    }
    if options["icon_theme"]:
        gtk_values["gtk-icon-theme-name"] = options["icon_theme"]
    if options["cursor_theme"]:
        gtk_values["gtk-cursor-theme-name"] = options["cursor_theme"]
        gtk_values["gtk-cursor-theme-size"] = str(options["cursor_size"])
    for version in ("gtk-3.0", "gtk-4.0"):
        target = _CONFIG / version / "settings.ini"
        _update_ini(target, "Settings", gtk_values)
        written.append(str(target))

    qt_scheme = _CONFIG / "hyprdesk" / "theme" / "qtct.conf"
    _atomic_write(qt_scheme, _qt_color_scheme(palette))
    written.append(str(qt_scheme))
    for version in ("qt5ct", "qt6ct"):
        config = _CONFIG / version / f"{version}.conf"
        appearance = {"custom_palette": "true", "color_scheme_path": str(qt_scheme)}
        if options["icon_theme"]:
            appearance["icon_theme"] = options["icon_theme"]
        _update_ini(config, "Appearance", appearance)
        font = options["font_family"].replace(",", " ")
        qt_font = f'"{font},{options["font_size"]},-1,5,50,0,0,0,0,0,0,0,0,0,0,1"'
        _update_ini(config, "Fonts", {"general": qt_font, "fixed": qt_font})
        written.append(str(config))
    return written




def _apply_noctalia_runtime(mode: str) -> str:
    """Ask a running Noctalia shell to persist and activate the selected palette."""
    if not shutil.which("noctalia"):
        return "Noctalia CLI unavailable; its theme override is staged for the next shell start."
    commands = (
        ["noctalia", "msg", "color-scheme-set", "custom", "macOS"],
        ["noctalia", "msg", "theme-mode-set", mode],
        ["noctalia", "msg", "config-reload"],
    )
    failures = []
    for command in commands:
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=5, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            failures.append(str(error))
            continue
        if result.returncode:
            failures.append((result.stderr or result.stdout).strip() or f"{command[2]} failed")
    if failures:
        return "Noctalia override files were written; live shell activation needs attention: " + "; ".join(failures)
    return "Noctalia palette and mode activated live through its settings IPC."


def apply_theme(theme_id: str, mode: str = "dark") -> dict:
    palette = load_theme_palette(theme_id, mode)
    options = _system_options(theme_id)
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

    written.extend(_apply_toolkit_settings(options, mode, palette))
    hyprland_status = _apply_hyprland_theme(options, palette)

    # Noctalia owns shell surfaces; use isolated alphabetical overrides and
    # never replace the user's config.toml or settings state.
    theme_dir = _theme_dirs()[theme_id]
    noctalia_dir = _CONFIG / "noctalia"
    palette_dir = noctalia_dir / "palettes"
    for source in sorted(theme_dir.glob("*.toml")):
        if source.name == "system.toml":
            continue
        target = noctalia_dir / ("99-hyprdesk-" + source.name)
        if target.exists():
            _backup(target)
        _atomic_write(target, source.read_text(encoding="utf-8"))
        written.append(str(target))
    palette_source = _palette_file(theme_dir)
    palette_target = palette_dir / "macOS.json"
    if palette_target.exists():
        _backup(palette_target)
    _atomic_write(palette_target, palette_source.read_text(encoding="utf-8"))
    written.append(str(palette_target))
    noctalia_status = _apply_noctalia_runtime(mode)

    state = _DATA / "active-theme.json"
    _atomic_write(state, json.dumps({"theme": theme_id, "mode": mode}, indent=2) + "\n")
    return {
        "theme": theme_id, "mode": mode, "files": written, "state": str(state),
        "hyprland": hyprland_status,
        "noctalia": noctalia_status,
        "qt_note": "Qt widgets use QPalette through qt5ct/qt6ct; applications need the matching platform-theme plugin and a restart.",
        "restart_note": "Restart GTK/Qt applications; reload or restart Noctalia to load its override TOML and palette.",
    }


def active_theme() -> dict:
    path = _DATA / "active-theme.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("theme") in _theme_dirs() and data.get("mode") in ("dark", "light"):
            return data
    except (OSError, json.JSONDecodeError, AttributeError):
        pass
    return {"theme": "macos" if "macos" in _theme_dirs() else "", "mode": "dark"}
