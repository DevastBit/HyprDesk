from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from module_manager import ModuleError

ADDRESS_PATTERN = re.compile(r"^0x[0-9a-fA-F]+$")
WORKSPACE_PATTERN = re.compile(r"^(?:-?[0-9]+|name:[A-Za-z0-9_. -]{1,64})$")
MONITOR_PATTERN = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")
MINIMIZED_WORKSPACE = "special:hyprdesk-minimized"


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


def _minimized_state_path() -> Path:
    base = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")).expanduser()
    return base / "hyprdesk" / "minimized-windows.json"


def _load_minimized() -> dict[str, dict[str, Any]]:
    path = _minimized_state_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except (OSError, json.JSONDecodeError) as error:
        raise ModuleError(f"Cannot read minimized-window state: {error}") from error
    if not isinstance(data, dict):
        raise ModuleError("Minimized-window state has an invalid format.")
    return {
        address: item for address, item in data.items()
        if ADDRESS_PATTERN.fullmatch(address) and isinstance(item, dict)
    }


def _save_minimized(items: dict[str, dict[str, Any]]) -> None:
    path = _minimized_state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(items, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o600)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def minimize_window(address: str) -> None:
    target = _address(address)
    window = next((item for item in list_windows() if item["address"] == target), None)
    if window is None:
        raise ModuleError("The selected window no longer exists.")
    if window["workspace_name"] == MINIMIZED_WORKSPACE:
        return
    items = _load_minimized()
    items[target] = {
        "workspace_id": window["workspace_id"],
        "workspace_name": window["workspace_name"],
        "monitor": window["monitor"],
        "title": window["title"],
    }
    _save_minimized(items)
    try:
        _dispatch("movetoworkspacesilent", f"{MINIMIZED_WORKSPACE},address:{target}")
    except ModuleError:
        items.pop(target, None)
        _save_minimized(items)
        raise


def restore_window(address: str) -> None:
    target = _address(address)
    items = _load_minimized()
    saved = items.get(target)
    if saved is None:
        raise ModuleError("This window is not managed as minimized by HyprDesk.")
    existing = next((item for item in list_windows() if item["address"] == target), None)
    if existing is None:
        items.pop(target, None)
        _save_minimized(items)
        raise ModuleError("The minimized window no longer exists; its stale record was cleared.")
    workspace = str(saved.get("workspace_name") or saved.get("workspace_id") or "")
    if not workspace:
        raise ModuleError("The original workspace is missing from the restore record.")
    if not workspace.startswith("name:") and not re.fullmatch(r"-?[0-9]+", workspace):
        workspace = str(saved.get("workspace_id") or "")
    if not workspace:
        raise ModuleError("The original workspace selector is invalid.")
    _dispatch("movetoworkspacesilent", f"{workspace},address:{target}")
    items.pop(target, None)
    _save_minimized(items)


def restore_all_minimized() -> int:
    items = _load_minimized()
    restored = 0
    failures = []
    for address in list(items):
        try:
            restore_window(address)
            restored += 1
        except ModuleError as error:
            if "no longer exists" in str(error):
                continue
            failures.append(f"{address}: {error}")
    if failures:
        raise ModuleError("Some minimized windows could not be restored: " + "; ".join(failures))
    return restored


def list_windows() -> list[dict[str, Any]]:
    windows = _json_array("clients")
    minimized = _load_minimized()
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
            "minimized": address in minimized,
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
    result = []
    for item in _json_array("monitors"):
        if not item.get("name"):
            continue
        result.append({
            "name": str(item["name"]),
            "description": str(item.get("description") or ""),
            "make": str(item.get("make") or ""),
            "model": str(item.get("model") or ""),
            "serial": str(item.get("serial") or ""),
            "width": int(item.get("width", 0) or 0),
            "height": int(item.get("height", 0) or 0),
            "refresh_rate": float(item.get("refreshRate", 0) or 0),
            "scale": float(item.get("scale", 1.0) or 1.0),
            "transform": int(item.get("transform", 0) or 0),
            "x": int(item.get("x", 0) or 0),
            "y": int(item.get("y", 0) or 0),
            "focused": bool(item.get("focused", False)),
            "disabled": bool(item.get("disabled", False)),
            "available_modes": [str(mode) for mode in item.get("availableModes", []) if mode],
        })
    return result


def focus_monitor(name: str) -> None:
    if not MONITOR_PATTERN.fullmatch(name):
        raise ModuleError("Invalid monitor name.")
    _dispatch("focusmonitor", name)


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


SUPPORTED_LAYOUTS = {"dwindle", "master", "scrolling"}


def current_layout() -> str:
    try:
        value = json.loads(_hyprctl("getoption", "general:layout", "-j"))
    except json.JSONDecodeError as error:
        raise ModuleError("Hyprland returned an invalid layout setting.") from error
    if not isinstance(value, dict):
        raise ModuleError("Hyprland returned an invalid layout setting.")
    return str(value.get("str") or value.get("value") or "unknown")


def set_layout(layout: str) -> None:
    if layout not in SUPPORTED_LAYOUTS:
        raise ModuleError("Supported layouts are dwindle, master and scrolling.")
    _hyprctl("keyword", "general:layout", layout)


def adjust_split_ratio(delta: float) -> None:
    if isinstance(delta, bool) or not isinstance(delta, (int, float)):
        raise ModuleError("Split ratio adjustment must be numeric.")
    if not -0.5 <= float(delta) <= 0.5 or float(delta) == 0:
        raise ModuleError("Split ratio adjustment must be between -0.5 and 0.5.")
    _dispatch("splitratio", f"{float(delta):+g}")
