from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any


def _mask_comments(source: str) -> str:
    output = list(source)
    index = 0
    quote = ""
    while index < len(source):
        char = source[index]
        if quote:
            if char == "\\":
                index += 2
                continue
            if char == quote:
                quote = ""
            index += 1
            continue
        if char in ("'", '"'):
            quote = char
            index += 1
            continue
        if source.startswith("--", index):
            if source.startswith("--[[", index):
                end = source.find("]]", index + 4)
                end = len(source) if end < 0 else end + 2
            else:
                end = source.find("\n", index)
                end = len(source) if end < 0 else end
            for pos in range(index, end):
                if output[pos] != "\n":
                    output[pos] = " "
            index = end
            continue
        index += 1
    return "".join(output)


def _matching(source: str, start: int, opening: str = "(", closing: str = ")") -> int:
    depth = 0
    quote = ""
    index = start
    while index < len(source):
        char = source[index]
        if quote:
            if char == "\\":
                index += 2
                continue
            if char == quote:
                quote = ""
            index += 1
            continue
        if char in ("'", '"'):
            quote = char
        elif char == opening:
            depth += 1
        elif char == closing:
            depth -= 1
            if depth == 0:
                return index
        index += 1
    return -1


def _split_arguments(source: str) -> list[str]:
    parts = []
    start = 0
    stack = []
    quote = ""
    index = 0
    pairs = {")": "(", "}": "{", "]": "["}
    while index < len(source):
        char = source[index]
        if quote:
            if char == "\\":
                index += 2
                continue
            if char == quote:
                quote = ""
        elif char in ("'", '"'):
            quote = char
        elif char in "({[":
            stack.append(char)
        elif char in ")}]":
            if stack and stack[-1] == pairs[char]:
                stack.pop()
        elif char == "," and not stack:
            parts.append(source[start:index].strip())
            start = index + 1
        index += 1
    tail = source[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def _lua_string(expression: str) -> str | None:
    expression = expression.strip()
    if not expression or expression[0] not in ("'", '"'):
        return None
    try:
        value = ast.literal_eval(expression)
    except (ValueError, SyntaxError):
        return None
    return value if isinstance(value, str) else None


def _resolve_string(expression: str, variables: dict[str, str]) -> str | None:
    parts = re.split(r"\s*\.\.\s*", expression.strip())
    if not parts:
        return None
    resolved = []
    for part in parts:
        literal = _lua_string(part)
        if literal is not None:
            resolved.append(literal)
            continue
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", part) and part in variables:
            resolved.append(variables[part])
            continue
        return None
    return "".join(resolved)


def _flags(expression: str) -> dict[str, Any]:
    result: dict[str, Any] = {}
    if not expression.startswith("{"):
        return result
    device_match = re.search(
        r'device\s*=\s*\{\s*inclusive\s*=\s*(true|false)\s*,\s*list\s*=\s*\{([^}]*)\}\s*\}',
        expression,
        re.DOTALL,
    )
    if device_match:
        names = re.findall(r'"([^"]+)"', device_match.group(2))
        result["device"] = {"inclusive": device_match.group(1) == "true", "list": names}
    for match in re.finditer(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(true|false|'[^']*'|\"[^\"]*\")", expression):
        key, value = match.groups()
        if value == "true":
            result[key] = True
        elif value == "false":
            result[key] = False
        else:
            result[key] = _lua_string(value) or value[1:-1]
    return result


def _action(expression: str, variables: dict[str, str] | None = None) -> dict[str, Any]:
    value = expression.strip()
    variables = variables or {}
    match = re.match(r"^(hl\.dsp\.[A-Za-z0-9_.]+)\s*\((.*)\)$", value, re.DOTALL)
    if match:
        path, arguments = match.groups()
        path = path.removeprefix("hl.dsp.")
        if path == "exec_cmd":
            argument_list = _split_arguments(arguments)
            command = _resolve_string(argument_list[0], variables) if argument_list else None
            if command is not None:
                return {
                    "dispatcher": "exec_cmd",
                    "args": command,
                    "lua_expression": value,
                    "action_kind": "lua" if len(argument_list) > 1 else "command",
                    "source_expression": value,
                    "source_resolved": True,
                }
        return {
            "dispatcher": path,
            "args": arguments.strip(),
            "lua_expression": value,
            "action_kind": "dispatcher",
            "source_expression": value,
            "source_resolved": True,
        }
    if value.startswith("function"):
        calls = re.findall(r"hl\.dsp\.([A-Za-z0-9_.]+)\s*\(", value)
        return {
            "dispatcher": "__lua",
            "args": "",
            "lua_expression": value,
            "action_kind": "lua",
            "source_expression": value,
            "source_resolved": True,
            "callback_actions": calls,
        }
    return {
        "dispatcher": "__lua",
        "args": "",
        "lua_expression": value,
        "action_kind": "lua",
        "source_expression": value,
        "source_resolved": value.startswith("hl.dsp."),
    }


def scan_lua_keybinds(config_dir: Path, max_files: int = 512) -> dict[str, list[dict[str, Any]]]:
    index: dict[str, list[dict[str, Any]]] = {}
    if not config_dir.is_dir():
        return index
    ignored = {".git", "cache", "vendor", "node_modules"}
    files = []
    try:
        for path in config_dir.rglob("*.lua"):
            if any(part in ignored for part in path.parts):
                continue
            if len(files) >= max_files:
                break
            try:
                if path.is_file() and path.stat().st_size <= 2 * 1024 * 1024:
                    files.append(path)
            except OSError:
                continue
    except OSError:
        return index

    files.sort()
    global_variables: dict[str, str] = {}
    for candidate in files:
        try:
            candidate_source = _mask_comments(candidate.read_text(encoding="utf-8"))
        except (OSError, UnicodeError):
            continue
        for variable in re.finditer(
            r'(?m)^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*"([^"]*)"',
            candidate_source,
        ):
            global_variables[variable.group(1)] = variable.group(2)
        for variable in re.finditer(
            r"(?m)^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*'([^']*)'",
            candidate_source,
        ):
            global_variables[variable.group(1)] = variable.group(2)

    for path in files:
        try:
            original = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        source = _mask_comments(original)
        submap_resets = {}
        for definition in re.finditer(
            r'hl\.define_submap\s*\(\s*"([^"]+)"\s*,?\s*',
            source,
        ):
            submap_name = definition.group(1)
            tail = source[definition.end():definition.end() + 180]
            reset_match = re.match(r'"([^"]+)"\s*,\s*function', tail)
            if reset_match:
                submap_resets[submap_name] = reset_match.group(1)
            elif re.match(r"function\\s*\\(", tail):
                submap_resets.setdefault(submap_name, "")
            else:
                submap_resets[submap_name] = "__dynamic__"
        variables = dict(global_variables)
        for variable in re.finditer(r'\b(?:local\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*"([^"]*)"', source):
            variables[variable.group(1)] = variable.group(2)
        for variable in re.finditer(r"\b(?:local\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*'([^']*)'", source):
            variables[variable.group(1)] = variable.group(2)
        for match in re.finditer(r"\bhl\.bind\s*\(", source):
            opening = source.find("(", match.start())
            closing = _matching(source, opening)
            if closing < 0:
                continue
            arguments = _split_arguments(source[opening + 1:closing])
            if len(arguments) < 2:
                continue
            key = _resolve_string(arguments[0], variables)
            if key is None:
                continue
            action = _action(arguments[1], variables)
            flags = _flags(arguments[2]) if len(arguments) > 2 else {}
            line = original.count("\n", 0, match.start()) + 1
            item = {
                **action,
                "key_source": key,
                "flags": flags,
                "source_file": str(path),
                "source_line": line,
                "source_expression": arguments[1].strip(),
                "source_description": str(flags.get("description", "")),
                "submap_resets": submap_resets,
            }
            index.setdefault(key.casefold(), []).append(item)
    return index
