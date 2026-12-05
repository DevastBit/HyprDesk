from __future__ import annotations

import configparser
import os
import re
import shlex
from pathlib import Path

from module_manager import ModuleError

CONFIG_HOME = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")).expanduser()
USER_DIR = CONFIG_HOME / "autostart"
SYSTEM_DIRS = [
    Path(part).expanduser() / "autostart"
    for part in os.environ.get("XDG_CONFIG_DIRS", "/etc/xdg").split(":")
    if part
]


def _parse(path: Path) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(interpolation=None, delimiters=("="), strict=False)
    parser.optionxform = str
    try:
        with path.open("r", encoding="utf-8") as stream:
            parser.read_file(stream)
    except (OSError, configparser.Error, UnicodeError) as error:
        raise ModuleError(f"Cannot read startup entry {path.name}: {error}") from error
    if not parser.has_section("Desktop Entry") or parser.get("Desktop Entry", "Type", fallback="") != "Application":
        raise ModuleError(f"{path.name} is not a valid Application desktop entry.")
    return parser


def _hidden(parser: configparser.ConfigParser) -> bool:
    return parser.getboolean("Desktop Entry", "Hidden", fallback=False)


def list_startup_apps() -> list[dict[str, str | bool]]:
    entries: dict[str, dict[str, str | bool]] = {}
    for directory in SYSTEM_DIRS:
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.desktop")):
            try:
                parser = _parse(path)
                entries.setdefault(path.name, {
                    "filename": path.name,
                    "name": parser.get("Desktop Entry", "Name", fallback=path.stem),
                    "exec": parser.get("Desktop Entry", "Exec", fallback=""),
                    "enabled": not _hidden(parser),
                    "scope": "system",
                    "path": str(path),
                })
            except ModuleError:
                continue
    if USER_DIR.is_dir():
        for path in sorted(USER_DIR.glob("*.desktop")):
            try:
                parser = _parse(path)
                hidden = _hidden(parser)
                if hidden:
                    # Hidden user entries mask same-named system entries.
                    entries[path.name] = {
                        "filename": path.name,
                        "name": parser.get("Desktop Entry", "Name", fallback=path.stem),
                        "exec": parser.get("Desktop Entry", "Exec", fallback=""),
                        "enabled": False,
                        "scope": "user override" if path.name in entries else "user",
                        "path": str(path),
                    }
                else:
                    entries[path.name] = {
                        "filename": path.name,
                        "name": parser.get("Desktop Entry", "Name", fallback=path.stem),
                        "exec": parser.get("Desktop Entry", "Exec", fallback=""),
                        "enabled": True,
                        "scope": "user",
                        "path": str(path),
                    }
            except ModuleError:
                continue
    return sorted(entries.values(), key=lambda item: str(item["name"]).casefold())


def _write(path: Path, name: str, command: str, hidden: bool = False) -> None:
    if not name.strip() or len(name) > 100 or any(ord(c) < 32 for c in name):
        raise ModuleError("Startup application name must be 1–100 printable characters.")
    if not command.strip() or len(command) > 1024 or any(ord(c) < 32 for c in command):
        raise ModuleError("Provide a valid startup command (max 1024 characters).")
    try:
        argv = shlex.split(command)
    except ValueError as error:
        raise ModuleError(f"Invalid command quoting: {error}") from error
    if not argv or any("%" in arg for arg in argv):
        raise ModuleError("Command must be a normal executable command without desktop field-code placeholders.")
    path.parent.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9_.-]+", "-", name).strip("-.").lower()[:48] or "application"
    if path.suffix != ".desktop" or not re.fullmatch(r"[A-Za-z0-9_.-]+\.desktop", path.name):
        raise ModuleError("Invalid startup entry filename.")
    escaped_name = name.replace("\\", "\\\\").replace('"', '\\"')
    escaped_exec = shlex.join(argv)
    escaped_exec = escaped_exec.replace("\\", "\\\\").replace('"', '\\"')
    content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f'Name="{escaped_name}"\n'
        f'Exec="{escaped_exec}"\n'
        "Terminal=false\n"
        f"Hidden={'true' if hidden else 'false'}\n"
        "X-GNOME-Autostart-enabled=true\n"
    )
    temporary = path.with_suffix(".desktop.tmp")
    try:
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(path)
        path.chmod(0o600)
    except OSError as error:
        temporary.unlink(missing_ok=True)
        raise ModuleError(f"Could not update startup entry: {error}") from error


def set_startup_enabled(filename: str, enabled: bool) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+\.desktop", filename):
        raise ModuleError("Invalid startup entry selection.")
    USER_DIR.mkdir(parents=True, exist_ok=True)
    target = USER_DIR / filename
    if target.exists():
        parser = _parse(target)
        name = parser.get("Desktop Entry", "Name", fallback=target.stem)
        command = parser.get("Desktop Entry", "Exec", fallback="")
        if enabled:
            if parser.get("Desktop Entry", "Hidden", fallback="").casefold() == "true":
                # A user override of a system entry is removed to reveal the system entry.
                system_exists = any((directory / filename).is_file() for directory in SYSTEM_DIRS)
                if system_exists:
                    target.unlink()
                    return
            _write(target, name, command, hidden=False)
        else:
            _write(target, name, command, hidden=True)
        return
    system_entry = next((directory / filename for directory in SYSTEM_DIRS if (directory / filename).is_file()), None)
    if system_entry is None:
        raise ModuleError("The selected startup entry no longer exists.")
    parser = _parse(system_entry)
    name = parser.get("Desktop Entry", "Name", fallback=system_entry.stem)
    command = parser.get("Desktop Entry", "Exec", fallback="")
    _write(target, name, command, hidden=not enabled)


def add_startup_app(name: str, command: str) -> str:
    safe_name = re.sub(r"[^A-Za-z0-9_.-]+", "-", name.strip()).strip("-.").lower()[:48] or "application"
    filename = safe_name + ".desktop"
    target = USER_DIR / filename
    if target.exists() or any((directory / filename).exists() for directory in SYSTEM_DIRS):
        raise ModuleError("A startup entry with this name already exists.")
    _write(target, name, command)
    return filename


def remove_startup_app(filename: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+\.desktop", filename):
        raise ModuleError("Invalid startup entry selection.")
    target = USER_DIR / filename
    if not target.is_file():
        raise ModuleError("Only user-owned startup entries can be removed.")
    target.unlink()
