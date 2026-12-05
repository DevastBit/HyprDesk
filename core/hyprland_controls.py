from __future__ import annotations

import json
import math
import re
from typing import Any

from module_manager import ModuleError
from hyprland_config import read_config, save_config

# Hyprland 0.57 uses dotted names for hyprctl getoption/keyword.
# These are intentionally allow-listed: the GUI cannot write arbitrary options.
OPTIONS = {
    "general.gaps_in": ("int", 0, 100, 5),
    "general.gaps_out": ("int", 0, 100, 20),
    "general.border_size": ("int", 0, 20, 1),
    "general.resize_on_border": ("bool", 0, 1, False),
    "general.extend_border_grab_area": ("int", 0, 100, 15),
    "general.snap.enabled": ("bool", 0, 1, False),
    "general.snap.monitor_gap": ("int", 0, 100, 10),
    "general.snap.window_gap": ("int", 0, 100, 10),
    "general.snap.respect_gaps": ("bool", 0, 1, False),
    "general.snap.border_overlap": ("bool", 0, 1, False),
    "decoration.rounding": ("int", 0, 100, 0),
    "decoration.active_opacity": ("float", 0.0, 1.0, 1.0),
    "decoration.inactive_opacity": ("float", 0.0, 1.0, 1.0),
    "decoration.blur.enabled": ("bool", 0, 1, True),
    "animations.enabled": ("bool", 0, 1, True),
    "input.sensitivity": ("float", -1.0, 1.0, 0.0),
    "input.accel_profile": ("string", "", "", ""),
    "input.follow_mouse": ("int", 0, 3, 1),
    "input.repeat_rate": ("int", 0, 200, 25),
    "input.repeat_delay": ("int", 0, 2000, 600),
    "input.natural_scroll": ("bool", 0, 1, False),
    "input.touchpad.natural_scroll": ("bool", 0, 1, False),
    "input.touchpad.disable_while_typing": ("bool", 0, 1, True),
    "input.touchpad.tap_to_click": ("bool", 0, 1, True),
    "gestures.workspace_swipe_distance": ("int", 0, 2000, 300),
    "gestures.workspace_swipe_cancel_ratio": ("float", 0.0, 1.0, 0.5),
    "gestures.workspace_swipe_min_speed_to_force": ("int", 0, 200, 30),
    "gestures.workspace_swipe_invert": ("bool", 0, 1, True),
    "gestures.workspace_swipe_forever": ("bool", 0, 1, False),
    "gestures.workspace_swipe_create_new": ("bool", 0, 1, True),
}
BEGIN_MARKER = "-- >>> HYPRDESK MANAGED APPEARANCE SETTINGS >>>"
END_MARKER = "-- <<< HYPRDESK MANAGED APPEARANCE SETTINGS <<<"
_MARKER_RE = re.compile(
    r"(?ms)^" + re.escape(BEGIN_MARKER) + r"\n.*?^" + re.escape(END_MARKER) + r"\n?"
)


def _hyprctl(*args: str) -> str:
    from hyprland_config import _hyprctl as run
    return run(*args)


def _coerce(option: str, value: Any) -> Any:
    kind, lower, upper, _default = OPTIONS[option]
    if kind == "string":
        if option == "input.accel_profile" and value in ("", "adaptive", "flat", "custom"):
            return value
        raise ModuleError(f"{option} has an unsupported value.")
    if kind == "bool":
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)) and value in (0, 1):
            return bool(value)
        raise ModuleError(f"{option} must be a boolean.")
    if kind == "int":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or int(value) != value:
            raise ModuleError(f"{option} must be an integer.")
        result = int(value)
    else:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            raise ModuleError(f"{option} must be a finite number.")
        result = round(float(value), 3)
    if not lower <= result <= upper:
        raise ModuleError(f"{option} must be between {lower} and {upper}.")
    return result


def _read_option(option: str) -> Any:
    try:
        payload = json.loads(_hyprctl("-j", "getoption", option))
    except (json.JSONDecodeError, TypeError) as error:
        raise ModuleError(f"Hyprland returned invalid data for {option}.") from error
    if not isinstance(payload, dict):
        raise ModuleError(f"Hyprland returned an invalid value for {option}.")
    kind, _lower, _upper, default = OPTIONS[option]
    if kind == "bool":
        raw = payload.get("int", payload.get("bool", payload.get("value", default)))
        return bool(raw)
    if kind == "string":
        return _coerce(option, payload.get("str", payload.get("value", default)))
    raw = payload.get(kind, payload.get("value", default))
    if isinstance(raw, str):
        try:
            raw = float(raw) if kind == "float" else int(raw)
        except ValueError as error:
            raise ModuleError(
                f"{option} is not a simple scalar value and cannot be edited by this control."
            ) from error
    return _coerce(option, raw)


def get_settings() -> dict[str, Any]:
    return {option: _read_option(option) for option in OPTIONS}


def _render_block(values: dict[str, Any]) -> str:
    groups: dict[str, dict[str, Any]] = {}
    for option, value in values.items():
        section, *nested, name = option.split(".")
        target = groups.setdefault(section, {})
        for part in nested:
            target = target.setdefault(part, {})
        target[name] = value

    lines = [BEGIN_MARKER, "hl.config({"]
    def emit(mapping: dict[str, Any], depth: int = 0) -> None:
        indent = "    " * depth
        for key, value in mapping.items():
            if isinstance(value, dict):
                lines.append(f"{indent}{key} = {{")
                emit(value, depth + 1)
                lines.append(f"{indent}}},")
            else:
                rendered = ("true" if value else "false") if isinstance(value, bool) else json.dumps(value) if isinstance(value, str) else str(value)
                lines.append(f"{indent}{key} = {rendered},")
    emit(groups)
    lines.extend(["})", END_MARKER])
    return "\n".join(lines) + "\n"


def save_settings(updates: dict[str, Any]) -> str:
    if not isinstance(updates, dict) or not updates:
        raise ModuleError("No appearance settings were supplied.")
    unknown = set(updates) - set(OPTIONS)
    if unknown:
        raise ModuleError("Unsupported Hyprland setting(s): " + ", ".join(sorted(unknown)))

    values = get_settings()
    for option, value in updates.items():
        values[option] = _coerce(option, value)

    current = read_config()
    begin_count = current.count(BEGIN_MARKER)
    end_count = current.count(END_MARKER)
    if begin_count != end_count or begin_count > 1:
        raise ModuleError("HyprDesk's managed appearance block is damaged; refusing to overwrite it.")
    block = _render_block(values)
    if begin_count:
        updated = _MARKER_RE.sub(block, current, count=1)
        if updated == current and block not in current:
            raise ModuleError("Could not safely locate the managed appearance block.")
    else:
        updated = current.rstrip() + "\n\n" + block
    backup = save_config(updated)
    return backup.name



def list_input_devices() -> list[dict[str, Any]]:
    try:
        payload = json.loads(_hyprctl("-j", "devices"))
    except (json.JSONDecodeError, TypeError) as error:
        raise ModuleError("Hyprland returned invalid input-device data.") from error
    if not isinstance(payload, dict):
        raise ModuleError("Hyprland returned an invalid input-device inventory.")
    result = []
    for key, label in (
        ("keyboards", "Keyboard"),
        ("mice", "Mouse"),
        ("tablets", "Tablet"),
        ("touch", "Touch device"),
    ):
        devices = payload.get(key, [])
        if not isinstance(devices, list):
            continue
        for device in devices:
            if not isinstance(device, dict):
                continue
            name = str(device.get("name") or device.get("address") or "Unnamed device")
            result.append({
                "type": label,
                "name": name,
                "default": bool(device.get("main", device.get("default", False))),
                "active_keymap": str(device.get("active_keymap") or ""),
            })
    return result
