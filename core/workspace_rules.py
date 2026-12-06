from __future__ import annotations

import json
import re
import uuid
from typing import Any

from module_manager import ModuleError
from hyprland_config import read_config, save_config

BEGIN = "-- HYPRDESK WORKSPACE RULES BEGIN"
END = "-- HYPRDESK WORKSPACE RULES END"
MARKER = re.compile(r"(?ms)^" + re.escape(BEGIN) + r"\n.*?^" + re.escape(END) + r"\n?")
BOOL_FIELDS = {"default", "persistent", "no_border", "no_shadow", "no_rounding", "decorate"}
INT_FIELDS = {"border_size": (0, 20)}
STRING_FIELDS = {"monitor": 128, "layout": 32, "animation": 48, "default_name": 64}
GAP_FIELDS = {"gaps_in", "gaps_out", "float_gaps"}


def _quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _validate(rule: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(rule, dict):
        raise ModuleError("Workspace rule must be an object.")
    name = str(rule.get("name", "")).strip()
    selector = str(rule.get("workspace", "")).strip()
    values = rule.get("values", {})
    if not name or len(name) > 48 or not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ModuleError("Rule name may contain only letters, numbers, _ and - (1–48 characters).")
    if not selector or len(selector) > 160 or not re.fullmatch(r"[A-Za-z0-9_:.@\-\[\] ]+", selector):
        raise ModuleError("Enter a valid workspace selector, such as 2, name:coding or special:scratchpad.")
    if not isinstance(values, dict) or not values:
        raise ModuleError("Choose at least one workspace behavior.")
    clean: dict[str, Any] = {}
    for key, value in values.items():
        if key in BOOL_FIELDS:
            if not isinstance(value, bool):
                raise ModuleError(f"{key} must be enabled or disabled.")
            clean[key] = value
        elif key in INT_FIELDS:
            if isinstance(value, bool):
                raise ModuleError(f"{key} must be an integer.")
            try:
                number = int(value)
            except (TypeError, ValueError) as error:
                raise ModuleError(f"{key} must be an integer.") from error
            low, high = INT_FIELDS[key]
            if not low <= number <= high:
                raise ModuleError(f"{key} must be between {low} and {high}.")
            clean[key] = number
        elif key in STRING_FIELDS:
            text = str(value).strip()
            if not text or len(text) > STRING_FIELDS[key] or any(ord(c) < 32 for c in text):
                raise ModuleError(f"Provide a valid {key} value.")
            if key == "layout" and text not in {"dwindle", "master", "scrolling"}:
                raise ModuleError("Layout must be dwindle, master or scrolling.")
            clean[key] = text
        elif key in GAP_FIELDS:
            if isinstance(value, bool):
                raise ModuleError(f"{key} must be an integer from 0 to 200.")
            try:
                number = int(value)
            except (TypeError, ValueError) as error:
                raise ModuleError(f"{key} must be an integer from 0 to 200.") from error
            if not 0 <= number <= 200:
                raise ModuleError(f"{key} must be an integer from 0 to 200.")
            clean[key] = number
        else:
            raise ModuleError(f"Unsupported workspace rule field: {key}")
    return {"id": str(rule.get("id") or uuid.uuid4().hex[:12]), "name": name,
            "workspace": selector, "values": clean}


def _read(config: str) -> list[dict[str, Any]]:
    if config.count(BEGIN) != config.count(END) or config.count(BEGIN) > 1:
        raise ModuleError("HyprDesk workspace-rule block is damaged; refusing to modify it.")
    if not config.count(BEGIN):
        return []
    match = MARKER.search(config)
    if not match:
        raise ModuleError("Could not safely locate the managed workspace-rule block.")
    rules = []
    for line in match.group(0).splitlines():
        if line.startswith("-- HYPRDESK_WORKSPACE_RULE "):
            try:
                rules.append(_validate(json.loads(line[len("-- HYPRDESK_WORKSPACE_RULE "):])))
            except (json.JSONDecodeError, TypeError) as error:
                raise ModuleError("A saved HyprDesk workspace-rule record is malformed.") from error
    return rules


def list_rules() -> list[dict[str, Any]]:
    return _read(read_config())


def _render(rules: list[dict[str, Any]]) -> str:
    lines = [BEGIN]
    for raw in rules:
        rule = _validate(raw)
        lines.append("-- HYPRDESK_WORKSPACE_RULE " + json.dumps(rule, ensure_ascii=False, sort_keys=True))
        fields = ["workspace = " + _quote(rule["workspace"])]
        for key, value in rule["values"].items():
            if isinstance(value, bool):
                rendered = "true" if value else "false"
            elif isinstance(value, int):
                rendered = str(value)
            elif key in GAP_FIELDS:
                rendered = _quote(value)
            else:
                rendered = _quote(value)
            fields.append(key + " = " + rendered)
        lines.append("hl.workspace_rule({ " + ", ".join(fields) + " })")
    lines.append(END)
    return "\n".join(lines) + "\n"


def _save(config: str, rules: list[dict[str, Any]]) -> str:
    block = _render(rules)
    if BEGIN in config:
        updated, count = MARKER.subn(block, config, count=1)
        if count != 1:
            raise ModuleError("Could not safely replace the managed workspace-rule block.")
    else:
        updated = config.rstrip() + "\n\n" + block
    return save_config(updated).name


def save_rule(rule: dict[str, Any]) -> str:
    validated = _validate(rule)
    config = read_config()
    rules = _read(config)
    if any(item["name"] == validated["name"] and item["id"] != validated["id"] for item in rules):
        raise ModuleError("Workspace-rule names must be unique.")
    rules = [item for item in rules if item["id"] != validated["id"]]
    rules.append(validated)
    return _save(config, rules)


def delete_rule(rule_id: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,48}", str(rule_id)):
        raise ModuleError("Invalid workspace-rule ID.")
    config = read_config()
    rules = _read(config)
    updated = [item for item in rules if item["id"] != rule_id]
    if len(updated) == len(rules):
        raise ModuleError("The selected workspace rule no longer exists.")
    return _save(config, updated)
