from __future__ import annotations

import json
import re
import uuid
from typing import Any

from module_manager import ModuleError
from hyprland_config import read_config, save_config

BEGIN = "-- HYPRDESK WINDOW RULES BEGIN"
END = "-- HYPRDESK WINDOW RULES END"
MARKER = re.compile(
    r"(?ms)^" + re.escape(BEGIN) + r"\n.*?^" + re.escape(END) + r"\n?"
)
MATCH_FIELDS = {"class", "title", "initial_class", "initial_title", "tag"}
EFFECT_FIELDS = {
    "float": "bool", "fullscreen": "bool", "pin": "bool", "center": "bool",
    "no_blur": "bool", "no_shadow": "bool", "no_anim": "bool", "no_focus": "bool",
    "workspace": "string", "monitor": "string", "size": "size",
    "opacity": "opacity", "rounding": "int",
}


def _quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _validate(rule: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(rule, dict):
        raise ModuleError("Window rule must be an object.")
    name = str(rule.get("name", "")).strip()
    match_field = str(rule.get("match_field", "class"))
    match_value = str(rule.get("match_value", "")).strip()
    effect = str(rule.get("effect", "float"))
    value = rule.get("value", True)
    if not name or len(name) > 48 or not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ModuleError("Rule name may contain only letters, numbers, _ and - (1–48 characters).")
    if match_field not in MATCH_FIELDS or not match_value or len(match_value) > 256:
        raise ModuleError("Choose a supported match field and provide a match value (max 256 characters).")
    if any(ord(char) < 32 for char in match_value):
        raise ModuleError("Match values cannot contain control characters or newlines.")
    if effect not in EFFECT_FIELDS:
        raise ModuleError("Unsupported window-rule effect.")
    kind = EFFECT_FIELDS[effect]
    if kind == "bool":
        if not isinstance(value, bool):
            raise ModuleError("This effect requires an on/off value.")
    elif kind == "string":
        value = str(value).strip()
        if not value or len(value) > 128 or any(ord(c) < 32 for c in value):
            raise ModuleError("Provide a valid workspace or monitor value.")
    elif kind == "size":
        value = str(value).strip()
        if not re.fullmatch(r"[0-9]{2,5} [0-9]{2,5}", value):
            raise ModuleError("Size must be two pixel values, for example: 900 600.")
    elif kind == "opacity":
        try:
            value = float(value)
        except (TypeError, ValueError) as error:
            raise ModuleError("Opacity must be between 0.1 and 1.0.") from error
        if not 0.1 <= value <= 1.0:
            raise ModuleError("Opacity must be between 0.1 and 1.0.")
    elif kind == "int":
        try:
            value = int(value)
        except (TypeError, ValueError) as error:
            raise ModuleError("Rounding must be an integer from 0 to 100.") from error
        if not 0 <= value <= 100:
            raise ModuleError("Rounding must be an integer from 0 to 100.")
    if match_field in {"class", "title", "initial_class", "initial_title"}:
        if re.search(r"\\\\[1-9]|\\\\k<|\\(\?([=!]|<[=!])|\\(\?>", match_value):
            raise ModuleError("Hyprland uses RE2 regular expressions; lookarounds and backreferences are not supported.")
        try:
            re.compile(match_value)
        except re.error as error:
            raise ModuleError(f"Invalid match regular expression: {error}") from error
    return {
        "id": str(rule.get("id") or uuid.uuid4().hex[:12]),
        "name": name,
        "match_field": match_field,
        "match_value": match_value,
        "effect": effect,
        "value": value,
    }


def _managed_rules(config: str) -> list[dict[str, Any]]:
    begin_count, end_count = config.count(BEGIN), config.count(END)
    if begin_count != end_count or begin_count > 1:
        raise ModuleError("HyprDesk window-rule block is damaged; refusing to modify it.")
    if not begin_count:
        return []
    match = MARKER.search(config)
    if not match:
        raise ModuleError("Could not safely locate the managed window-rule block.")
    rules = []
    for line in match.group(0).splitlines():
        if line.startswith("-- HYPRDESK_RULE "):
            try:
                rules.append(_validate(json.loads(line[len("-- HYPRDESK_RULE "):])))
            except (json.JSONDecodeError, TypeError) as error:
                raise ModuleError("A saved HyprDesk window-rule record is malformed.") from error
    return rules


def list_rules() -> list[dict[str, Any]]:
    return _managed_rules(read_config())


def _render(rules: list[dict[str, Any]]) -> str:
    lines = [BEGIN]
    for raw in rules:
        rule = _validate(raw)
        lines.append("-- HYPRDESK_RULE " + json.dumps(rule, ensure_ascii=False, sort_keys=True))
        effect, value = rule["effect"], rule["value"]
        if isinstance(value, bool):
            rendered = "true" if value else "false"
        elif effect == "opacity":
            rendered = _quote(f"{value:g} override")
        elif effect == "size":
            rendered = _quote(value)
        elif isinstance(value, (int, float)):
            rendered = str(value)
        else:
            rendered = _quote(str(value))
        lines.append(
            "hl.window_rule({ name = " + _quote("hyprdesk-" + rule["id"])
            + ", match = { " + rule["match_field"] + " = " + _quote(rule["match_value"])
            + " }, " + effect + " = " + rendered + " })"
        )
    lines.append(END)
    return "\n".join(lines) + "\n"


def save_rule(rule: dict[str, Any]) -> str:
    validated = _validate(rule)
    config = read_config()
    rules = _managed_rules(config)
    if any(item["name"] == validated["name"] and item["id"] != validated["id"] for item in rules):
        raise ModuleError("Window-rule names must be unique.")
    rules = [item for item in rules if item["id"] != validated["id"]]
    rules.append(validated)
    return _save(config, rules)


def delete_rule(rule_id: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,48}", str(rule_id)):
        raise ModuleError("Invalid window-rule ID.")
    config = read_config()
    rules = _managed_rules(config)
    updated = [item for item in rules if item["id"] != rule_id]
    if len(updated) == len(rules):
        raise ModuleError("The selected window rule no longer exists.")
    return _save(config, updated)


def _save(config: str, rules: list[dict[str, Any]]) -> str:
    block = _render(rules)
    if BEGIN in config:
        updated, count = MARKER.subn(block, config, count=1)
        if count != 1:
            raise ModuleError("Could not safely replace the managed window-rule block.")
    else:
        updated = config.rstrip() + "\n\n" + block
    return save_config(updated).name
