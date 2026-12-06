from __future__ import annotations

import json
import re
from typing import Any

from module_manager import ModuleError
from hyprland_config import read_config, save_config
from hyprland_controls import list_input_devices

BEGIN = "-- HYPRDESK MANAGED DEVICE SETTINGS BEGIN"
END = "-- HYPRDESK MANAGED DEVICE SETTINGS END"
MARKER = re.compile(r"(?ms)^" + re.escape(BEGIN) + r"\n.*?^" + re.escape(END) + r"\n?")
BOOL_FIELDS = {"enabled", "keybinds", "natural_scroll", "left_handed",
               "tap_to_click", "disable_while_typing"}
STRING_FIELDS = {"accel_profile": {"adaptive", "flat", "custom", ""}, 
                 "scroll_method": {"2fg", "edge", "on_button_down", "no_scroll"}}


def _quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _validate(name: str, values: dict[str, Any], require_connected: bool = True) -> tuple[str, dict[str, Any]]:
    name = str(name or "").strip()
    if not name or len(name) > 256 or any(ord(c) < 32 for c in name):
        raise ModuleError("Select a valid connected input device.")
    if require_connected:
        known = {item["name"] for item in list_input_devices()}
        if name not in known:
            raise ModuleError("That device is no longer connected. Refresh the input device list.")
    if not isinstance(values, dict) or not values:
        raise ModuleError("No per-device settings were supplied.")
    clean = {}
    for key, value in values.items():
        if key in BOOL_FIELDS:
            if not isinstance(value, bool):
                raise ModuleError(f"{key} must be a boolean.")
            clean[key] = value
        elif key == "sensitivity":
            try:
                number = float(value)
            except (TypeError, ValueError) as error:
                raise ModuleError("Sensitivity must be between -1 and 1.") from error
            if not -1 <= number <= 1:
                raise ModuleError("Sensitivity must be between -1 and 1.")
            clean[key] = round(number, 3)
        elif key == "scroll_factor":
            try:
                number = float(value)
            except (TypeError, ValueError) as error:
                raise ModuleError("Scroll factor must be between 0 and 100.") from error
            if not 0 <= number <= 100:
                raise ModuleError("Scroll factor must be between 0 and 100.")
            clean[key] = round(number, 3)
        elif key in STRING_FIELDS:
            text = str(value)
            if text not in STRING_FIELDS[key]:
                raise ModuleError(f"Unsupported {key} value.")
            clean[key] = text
        else:
            raise ModuleError(f"Unsupported per-device setting: {key}")
    return name, clean


def _read(config: str) -> dict[str, dict[str, Any]]:
    if config.count(BEGIN) != config.count(END) or config.count(BEGIN) > 1:
        raise ModuleError("HyprDesk device-settings block is damaged; refusing to modify it.")
    if not config.count(BEGIN):
        return {}
    match = MARKER.search(config)
    if not match:
        raise ModuleError("Could not safely locate the managed device-settings block.")
    result = {}
    for line in match.group(0).splitlines():
        if line.startswith("-- HYPRDESK_DEVICE "):
            try:
                item = json.loads(line[len("-- HYPRDESK_DEVICE "):])
                name, values = _validate(item["name"], item["values"], require_connected=False)
                result[name] = values
            except (KeyError, TypeError, json.JSONDecodeError) as error:
                raise ModuleError("A saved per-device settings record is malformed.") from error
    return result


def list_device_settings() -> dict[str, dict[str, Any]]:
    return _read(read_config())


def _render(devices: dict[str, dict[str, Any]]) -> str:
    lines = [BEGIN]
    for name, values in sorted(devices.items(), key=lambda item: item[0].casefold()):
        lines.append("-- HYPRDESK_DEVICE " + json.dumps(
            {"name": name, "values": values}, ensure_ascii=False, sort_keys=True
        ))
        fields = ["name = " + _quote(name)]
        for key, value in values.items():
            if isinstance(value, bool):
                rendered = "true" if value else "false"
            elif isinstance(value, (int, float)):
                rendered = str(value)
            else:
                rendered = _quote(value)
            fields.append(key + " = " + rendered)
        lines.append("hl.device({ " + ", ".join(fields) + " })")
    lines.append(END)
    return "\n".join(lines) + "\n"


def save_device_settings(name: str, values: dict[str, Any]) -> str:
    device, clean = _validate(name, values)
    config = read_config()
    devices = _read(config)
    devices[device] = clean
    block = _render(devices)
    if BEGIN in config:
        updated, count = MARKER.subn(block, config, count=1)
        if count != 1:
            raise ModuleError("Could not safely replace the managed device-settings block.")
    else:
        updated = config.rstrip() + "\n\n" + block
    return save_config(updated).name


def delete_device_settings(name: str) -> str:
    device = str(name or "")
    config = read_config()
    devices = _read(config)
    if device not in devices:
        raise ModuleError("No managed settings exist for this device.")
    del devices[device]
    block = _render(devices)
    updated, count = MARKER.subn(block, config, count=1)
    if count != 1:
        raise ModuleError("Could not safely replace the managed device-settings block.")
    return save_config(updated).name
