from __future__ import annotations

import json
import re
from typing import Any

from module_manager import ModuleError
from hyprland_config import read_config, save_config
from window_workspace import list_monitors

BEGIN = "-- HYPRDESK DISPLAY RULES BEGIN"
END = "-- HYPRDESK DISPLAY RULES END"
MARKER = re.compile(r"(?ms)^" + re.escape(BEGIN) + r"\n.*?^" + re.escape(END) + r"\n?")
CM_PRESETS = {"auto", "srgb", "dcip3", "dp3", "adobe", "wide", "edid", "hdr", "hdredid"}


def _quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _normal_mode(value: str) -> str:
    mode = re.sub(r"Hz$", "", str(value).strip())
    if "@" in mode:
        prefix, refresh = mode.rsplit("@", 1)
        if re.fullmatch(r"\d+(?:\.\d+)?", refresh):
            refresh = refresh.rstrip("0").rstrip(".")
        return prefix + "@" + refresh
    return mode


def _validate(rule: dict[str, Any], require_connected: bool = True) -> dict[str, Any]:
    if not isinstance(rule, dict):
        raise ModuleError("Display rule must be an object.")
    output = str(rule.get("output", "")).strip()
    if not output or len(output) > 128 or any(ord(c) < 32 for c in output):
        raise ModuleError("Select a valid monitor output.")
    monitors = list_monitors() if require_connected else []
    monitor = next((item for item in monitors if item["name"] == output), None)
    if require_connected and monitor is None:
        raise ModuleError("That monitor is no longer connected. Refresh the display list.")
    mode = _normal_mode(str(rule.get("mode", "preferred")))
    if mode not in {"preferred", "highres", "highrr", "maxwidth"}:
        if not re.fullmatch(r"\d{3,5}x\d{3,5}@\d{1,3}(?:\.\d{1,3})?", mode):
            raise ModuleError("Choose a listed monitor mode or a supported preset.")
        if require_connected:
            available = {_normal_mode(item) for item in monitor.get("available_modes", [])}
            if mode not in available:
                raise ModuleError("The selected mode is not in this monitor's available mode list.")
    position = str(rule.get("position", "auto")).strip()
    if position not in {"auto", "auto-right", "auto-left", "auto-up", "auto-down",
                        "auto-center-right", "auto-center-left", "auto-center-up", "auto-center-down"}:
        if not re.fullmatch(r"-?\d{1,5}x-?\d{1,5}", position):
            raise ModuleError("Position must be auto or XxY coordinates.")
    try:
        scale = float(rule.get("scale", 1.0))
    except (TypeError, ValueError) as error:
        raise ModuleError("Scale must be between 0.5 and 4.") from error
    if not 0.5 <= scale <= 4:
        raise ModuleError("Scale must be between 0.5 and 4.")
    transform = rule.get("transform", 0)
    vrr = rule.get("vrr", 0)
    bitdepth = rule.get("bitdepth", 8)
    for key, value, low, high in (("transform", transform, 0, 7), ("vrr", vrr, 0, 3), ("bitdepth", bitdepth, 8, 10)):
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            raise ModuleError(f"{key} is outside its supported range.")
    if bitdepth not in {8, 10}:
        raise ModuleError("Bit depth must be 8 or 10.")
    cm = str(rule.get("cm", "srgb"))
    if cm not in CM_PRESETS:
        raise ModuleError("Unsupported color-management preset.")
    return {
        "output": output, "mode": mode, "position": position, "scale": round(scale, 3),
        "transform": transform, "vrr": vrr, "bitdepth": bitdepth, "cm": cm,
    }


def _read(config: str) -> dict[str, dict[str, Any]]:
    if config.count(BEGIN) != config.count(END) or config.count(BEGIN) > 1:
        raise ModuleError("HyprDesk display-rule block is damaged; refusing to modify it.")
    if not config.count(BEGIN):
        return {}
    match = MARKER.search(config)
    if not match:
        raise ModuleError("Could not safely locate the managed display-rule block.")
    result = {}
    for line in match.group(0).splitlines():
        if line.startswith("-- HYPRDESK_DISPLAY "):
            try:
                item = json.loads(line[len("-- HYPRDESK_DISPLAY "):])
                rule = _validate(item, require_connected=False)
                result[rule["output"]] = rule
            except (json.JSONDecodeError, TypeError) as error:
                raise ModuleError("A saved display-rule record is malformed.") from error
    return result


def list_display_rules() -> dict[str, dict[str, Any]]:
    return _read(read_config())


def _render(rules: dict[str, dict[str, Any]]) -> str:
    lines = [BEGIN]
    for output, raw in sorted(rules.items(), key=lambda item: item[0].casefold()):
        rule = _validate(raw, require_connected=False)
        lines.append("-- HYPRDESK_DISPLAY " + json.dumps(rule, ensure_ascii=False, sort_keys=True))
        fields = [
            "output = " + _quote(rule["output"]),
            "mode = " + _quote(rule["mode"]),
            "position = " + _quote(rule["position"]),
            "scale = " + str(rule["scale"]),
            "transform = " + str(rule["transform"]),
            "vrr = " + str(rule["vrr"]),
            "bitdepth = " + str(rule["bitdepth"]),
            "cm = " + _quote(rule["cm"]),
        ]
        lines.append("hl.monitor({ " + ", ".join(fields) + " })")
    lines.append(END)
    return "\n".join(lines) + "\n"


def save_display_rule(rule: dict[str, Any]) -> str:
    validated = _validate(rule)
    config = read_config()
    rules = _read(config)
    rules[validated["output"]] = validated
    block = _render(rules)
    if BEGIN in config:
        updated, count = MARKER.subn(block, config, count=1)
        if count != 1:
            raise ModuleError("Could not safely replace the managed display-rule block.")
    else:
        updated = config.rstrip() + "\n\n" + block
    return save_config(updated).name


def delete_display_rule(output: str) -> str:
    config = read_config()
    rules = _read(config)
    if output not in rules:
        raise ModuleError("No managed display rule exists for that output.")
    del rules[output]
    updated, count = MARKER.subn(_render(rules), config, count=1)
    if count != 1:
        raise ModuleError("Could not safely replace the managed display-rule block.")
    return save_config(updated).name
