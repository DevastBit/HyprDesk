from __future__ import annotations

import json
import os
import re
import subprocess
from typing import Any

from module_manager import ModuleError

ADDRESS_PATTERN = re.compile(r"^0x[0-9a-fA-F]+$")
WORKSPACE_PATTERN = re.compile(r"^(?:-?[0-9]+|name:[A-Za-z0-9_. -]{1,64})$")
MONITOR_PATTERN = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")


def _hyprctl(*args: str) -> str:
    if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        raise ModuleError("Hyprland session is not available.")
    try:
        result = subprocess.run(
            ["hyprctl", *args],
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ModuleError(f"Could not communicate with Hyprland: {error}") from error
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or "unknown Hyprland error"
        raise ModuleError(detail)
    return result.stdout


def _json_array(command: str) -> list[dict[str, Any]]:
    try:
        value = json.loads(_hyprctl("-j", command))
    except json.JSONDecodeError as error:
        raise ModuleError(f"Hyprland returned invalid JSON for {command}.") from error
    if not isinstance(value, list):
        raise ModuleError(f"Hyprland returned an invalid {command} response.")
    return [item for item in value if isinstance(item, dict)]


def _address(value: str) -> str:
    if not ADDRESS_PATTERN.fullmatch(value):
        raise ModuleError("Invalid window address.")
    return value


def _workspace(value: str) -> str:
    value = value.strip()
    if not WORKSPACE_PATTERN.fullmatch(value):
        raise ModuleError("Workspace must be a numeric ID or a name: selector.")
    return value


def _dispatch(name: str, argument: str = "") -> None:
    args = ["dispatch", name]
    if argument:
        args.append(argument)
    _hyprctl(*args)


def list_windows() -> list[dict[str, Any]]:
    windows = _json_array("clients")
    result = []
    for item in windows:
        address = str(item.get("address", ""))
        if not ADDRESS_PATTERN.fullmatch(address):
            continue
        workspace = item.get("workspace") if isinstance(item.get("workspace"), dict) else {}
        result.append({
            "address": address,
            "title": str(item.get("title") or item.get("initialTitle") or "(untitled)"),
            "class": str(item.get("class") or item.get("initialClass") or ""),
            "workspace_id": workspace.get("id", ""),
            "workspace_name": str(workspace.get("name") or workspace.get("id") or ""),
            "monitor": str(item.get("monitor") if item.get("monitor") is not None else ""),
            "floating": bool(item.get("floating", False)),
            "fullscreen": int(item.get("fullscreen", 0) or 0) != 0,
            "pinned": bool(item.get("pinned", False)),
            "focused": bool(item.get("focusHistoryID", -1) == 0),
            "mapped": bool(item.get("mapped", True)),
        })
    return sorted(result, key=lambda row: (str(row["workspace_name"]), row["title"].casefold()))


def list_workspaces() -> list[dict[str, Any]]:
    workspaces = _json_array("workspaces")
    result = []
    for item in workspaces:
        result.append({
            "id": item.get("id", ""),
            "name": str(item.get("name") or item.get("id") or ""),
            "monitor": str(item.get("monitor") or ""),
            "windows": int(item.get("windows", 0) or 0),
            "focused": bool(item.get("focused", False)),
            "last_window": str(item.get("lastwindowtitle") or ""),
        })
    return sorted(result, key=lambda row: (str(row["monitor"]), str(row["name"])))


def list_monitors() -> list[dict[str, Any]]:
    return [
        {"name": str(item.get("name") or ""), "description": str(item.get("description") or "")}
        for item in _json_array("monitors")
        if item.get("name")
    ]


def focus_window(address: str) -> None:
    _dispatch("focuswindow", f"address:{_address(address)}")


def close_window(address: str) -> None:
    _dispatch("closewindow", f"address:{_address(address)}")


def toggle_floating(address: str) -> None:
    _dispatch("togglefloating", f"address:{_address(address)}")


def toggle_fullscreen(address: str) -> None:
    focus_window(address)
    _dispatch("fullscreen", "1")


def toggle_pin(address: str) -> None:
    _dispatch("pin", f"address:{_address(address)}")


def move_window(address: str, workspace: str) -> None:
    target = _workspace(workspace)
    _dispatch("movetoworkspacesilent", f"{target},address:{_address(address)}")


def focus_workspace(workspace: str) -> None:
    target = _workspace(workspace)
    _dispatch("workspace", target if target.startswith("name:") else target)


def create_workspace(name: str) -> None:
    value = name.strip()
    if not value or len(value) > 64 or any(ord(char) < 32 for char in value):
        raise ModuleError("Workspace name must contain 1 to 64 printable characters.")
    if value.startswith("name:"):
        value = value[5:]
    if re.fullmatch(r"-?[0-9]+", value):
        _dispatch("workspace", value)
    else:
        _dispatch("workspace", f"name:{value}")


def rename_workspace(workspace_id: int, name: str) -> None:
    if isinstance(workspace_id, bool) or not isinstance(workspace_id, int):
        raise ModuleError("Invalid workspace ID.")
    value = name.strip()
    if not value or len(value) > 64 or any(ord(char) < 32 for char in value):
        raise ModuleError("Workspace name must contain 1 to 64 printable characters.")
    _dispatch("renameworkspace", f"{workspace_id} {value}")


def move_workspace_to_monitor(workspace: str, monitor: str) -> None:
    target = _workspace(workspace)
    if not MONITOR_PATTERN.fullmatch(monitor):
        raise ModuleError("Invalid monitor name.")
    _dispatch("moveworkspacetomonitor", f"{target} {monitor}")
