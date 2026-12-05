from __future__ import annotations

import re
import subprocess
from typing import Any

from module_manager import ModuleError

UNIT_RE = re.compile(r"^[A-Za-z0-9:_.@\\-]+\\.service$")


def _run(*args: str, timeout: int = 12) -> str:
    try:
        result = subprocess.run(
            ["systemctl", "--user", *args],
            check=False, capture_output=True, text=True, timeout=timeout,
        )
    except FileNotFoundError as error:
        raise ModuleError("systemctl was not found; systemd user services are unavailable.") from error
    except subprocess.TimeoutExpired as error:
        raise ModuleError("The systemd user manager did not respond in time.") from error
    if result.returncode:
        message = (result.stderr or result.stdout).strip()
        raise ModuleError(message or f"systemctl --user {' '.join(args)} failed.")
    return result.stdout


def _unit_name(value: str) -> str:
    name = str(value or "").strip()
    if not UNIT_RE.fullmatch(name):
        raise ModuleError("Invalid service unit name.")
    return name


def _show(unit: str) -> dict[str, str]:
    output = _run(
        "show", unit, "--no-pager",
        "--property=Description,LoadState,ActiveState,SubState,UnitFileState,FragmentPath",
    )
    values: dict[str, str] = {}
    for line in output.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    return values


def list_services() -> list[dict[str, Any]]:
    # Include loaded units and installed unit files, including disabled units.
    loaded = _run("list-units", "--all", "--type=service", "--no-legend", "--no-pager")
    files = _run("list-unit-files", "--type=service", "--no-legend", "--no-pager")
    names: set[str] = set()
    for line in loaded.splitlines():
        parts = line.split()
        if parts and UNIT_RE.fullmatch(parts[0]):
            names.add(parts[0])
    for line in files.splitlines():
        parts = line.split()
        if parts and UNIT_RE.fullmatch(parts[0]):
            names.add(parts[0])

    result = []
    for name in sorted(names, key=str.casefold):
        try:
            props = _show(name)
        except ModuleError:
            continue
        result.append({
            "name": name,
            "description": props.get("Description", ""),
            "load_state": props.get("LoadState", "unknown"),
            "active_state": props.get("ActiveState", "unknown"),
            "sub_state": props.get("SubState", ""),
            "unit_file_state": props.get("UnitFileState", "unknown"),
            "fragment_path": props.get("FragmentPath", ""),
        })
    return result


def service_action(unit: str, action: str) -> str:
    name = _unit_name(unit)
    allowed = {"start", "stop", "restart", "reload", "enable", "disable"}
    if action not in allowed:
        raise ModuleError("Unsupported service action.")
    props = _show(name)
    if props.get("LoadState") in {"not-found", "error", "masked"}:
        raise ModuleError(f"{name} cannot be changed (load state: {props.get('LoadState')}).")
    _run(action, name)
    return f"{action.title()} requested for {name}."


def service_logs(unit: str, lines: int = 80) -> str:
    name = _unit_name(unit)
    if isinstance(lines, bool) or not isinstance(lines, int) or not 1 <= lines <= 300:
        raise ModuleError("Log line count must be between 1 and 300.")
    try:
        result = subprocess.run(
            ["journalctl", "--user", "-u", name, "-n", str(lines), "--no-pager", "--output=short-iso"],
            check=False, capture_output=True, text=True, timeout=12,
        )
    except FileNotFoundError as error:
        raise ModuleError("journalctl was not found.") from error
    except subprocess.TimeoutExpired as error:
        raise ModuleError("Reading service logs timed out.") from error
    if result.returncode:
        raise ModuleError((result.stderr or result.stdout).strip() or "Could not read service logs.")
    return result.stdout
