from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from pathlib import Path
from typing import Any

from lua_keybind_parser import scan_lua_keybinds

from module_manager import ModuleError, atomic_write, xdg_path

APP_CONFIG = xdg_path("XDG_CONFIG_HOME", ".config") / "hyprdesk"
STATE_FILE = APP_CONFIG / "keybinds.json"
GENERATED_FILE = APP_CONFIG / "keybinds.lua"
MAIN_CONFIG = Path(os.environ.get(
    "HYPRLAND_CONFIG",
    xdg_path("XDG_CONFIG_HOME", ".config") / "hypr" / "hyprland.lua",
)).expanduser()
BEGIN_MARKER = "-- >>> HyprDesk Visual Keybind Manager >>>"
END_MARKER = "-- <<< HyprDesk Visual Keybind Manager <<<"
KEY_PATTERN = re.compile(r"^[A-Za-z0-9_+!@#$%^&(){}:<>?.,/\\\\ -]{1,80}$")
ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")



_DISPATCHER_LABELS = {
    "exec": "Run an application or shell command",
    "execr": "Run a command without waiting",
    "killactive": "Close the focused window",
    "forcekillactive": "Force-close the focused window",
    "closewindow": "Close a selected window",
    "togglefloating": "Toggle floating / tiled mode",
    "setfloating": "Make the window floating",
    "settiled": "Return the window to tiled mode",
    "fullscreen": "Toggle fullscreen",
    "fakefullscreen": "Toggle fake fullscreen",
    "pin": "Pin or unpin the window",
    "movefocus": "Move focus to another direction",
    "movewindow": "Move the focused window",
    "resizeactive": "Resize the focused window",
    "moveactive": "Move the focused window",
    "workspace": "Switch workspace",
    "movetoworkspace": "Move window to a workspace and switch",
    "movetoworkspacesilent": "Move window to a workspace without switching",
    "focusworkspaceoncurrentmonitor": "Focus a workspace on this monitor",
    "togglespecialworkspace": "Toggle the special workspace",
    "focusmonitor": "Focus a monitor",
    "exit": "Exit Hyprland",
    "toggleopaque": "Toggle window opacity",
    "togglesplit": "Toggle split direction",
    "splitratio": "Change the split ratio",
    "pseudo": "Toggle pseudo-tile mode",
    "centerwindow": "Center the focused window",
    "cyclenext": "Focus the next window",
    "bringactivetotop": "Raise the focused window",
    "alterzorder": "Change window stacking order",
    "layoutmsg": "Send a message to the layout",
    "submap": "Switch keybind submap",
    "toggleswallow": "Toggle window swallowing",
    "forcerendererreload": "Reload the renderer",
    "dpms": "Turn displays on or off",
    "togglespecialworkspace": "Toggle the special workspace",
    "window.close": "Close the focused window",
    "window.float": "Toggle floating / tiled mode",
    "window.fullscreen": "Toggle fullscreen",
    "window.pseudo": "Toggle pseudo-tile mode",
    "window.move": "Move the focused window",
    "window.resize": "Resize the focused window",
    "window.cycle_next": "Focus the next window",
    "focus": "Change keyboard focus",
    "layout": "Change the active layout",
    "submap": "Switch keyboard submap",
    "workspace.toggle_special": "Toggle a special workspace",
    "workspace.focus": "Switch workspace",
}

_DIRECTION_LABELS = {
    "l": "left", "r": "right", "u": "up", "d": "down",
    "left": "left", "right": "right", "up": "up", "down": "down",
}
_APP_LABELS = {
    "kitty": "Kitty terminal", "foot": "Foot terminal", "alacritty": "Alacritty terminal",
    "wezterm": "WezTerm terminal", "konsole": "Konsole terminal",
    "firefox": "Firefox browser", "helium": "Helium browser",
    "chromium": "Chromium browser", "brave": "Brave browser",
    "dolphin": "Dolphin file manager", "thunar": "Thunar file manager",
    "nautilus": "Files application", "telegram-desktop": "Telegram",
    "codium": "VSCodium editor", "code": "Visual Studio Code",
}


def describe_binding(dispatcher: str, args: str = "", description: str = "") -> tuple[str, str]:
    """Return a human-readable action and an explanation without hiding raw arguments."""
    name = str(dispatcher or "").strip().lower()
    raw_args = str(args or "").strip()
    explicit = str(description or "").strip()
    try:
        parts = shlex.split(raw_args)
    except ValueError:
        parts = raw_args.split()
    detail = raw_args or "No arguments"

    if name == "__lua":
        label = explicit or "Lua callback (action not exposed by Hyprland)"
        reference = f"Opaque Lua registry reference: {raw_args}" if raw_args else "Hyprland does not expose the callback source through hyprctl"
        return label, reference

    if explicit:
        return explicit, f"Hyprland dispatcher: {name or 'unknown'} · {_DISPATCHER_LABELS.get(name, 'Unknown action')} · {detail}"

    if name in ("exec", "execr", "exec_cmd", "exec_raw"):
        command = raw_args if name in ("exec_cmd", "exec_raw") else (parts[0] if parts else "")
        executable = Path(command.split()[0]).name.lower() if command else ""
        app = _APP_LABELS.get(executable)
        if app:
            return f"Launch {app}", f"Command: {raw_args}"
        if command:
            return f"Run {Path(command.split()[0]).name}", f"Command: {raw_args}"
        return "Run a shell command", "No command was provided"

    lua_labels = {
        "window.close": "Close the focused window",
        "window.float": "Toggle floating / tiled mode",
        "window.fullscreen": "Toggle fullscreen",
        "window.pseudo": "Toggle pseudo-tile mode",
        "window.move": "Move the focused window",
        "window.resize": "Resize the focused window",
        "window.cycle_next": "Focus the next window",
        "focus": "Change keyboard focus",
        "layout": "Change the active layout",
        "submap": "Switch keyboard submap",
        "workspace.toggle_special": "Toggle a special workspace",
        "workspace.focus": "Switch workspace",
        "exit": "Exit Hyprland",
    }
    if name in lua_labels:
        return lua_labels[name], f"Lua dispatcher: hl.dsp.{name}({raw_args})"

    if name == "workspace":
        target = " ".join(parts)
        if target.startswith("name:"):
            return f"Switch to workspace {target[5:]}", f"Workspace target: {target}"
        if target.startswith("special:"):
            return f"Toggle special workspace {target[8:]}", f"Workspace target: {target}"
        if target in ("+1", "-1", "e+1", "e-1"):
            return "Switch to the next or previous workspace", f"Workspace selector: {target}"
        return f"Switch to workspace {target or '(unspecified)'}", f"Workspace selector: {detail}"

    if name in ("movetoworkspace", "movetoworkspacesilent"):
        target = " ".join(parts)
        behavior = "Move the window without changing the current workspace" if name.endswith("silent") else "Move the window and switch to its workspace"
        return f"{behavior}: {target or 'target not specified'}", f"Workspace target: {detail}"

    if name == "movefocus":
        direction = _DIRECTION_LABELS.get(parts[0].lower(), parts[0]) if parts else "specified"
        return f"Focus the window to the {direction}", f"Direction: {detail}"

    if name in ("moveactive", "movewindow", "resizeactive"):
        direction = " ".join(parts) or "using the configured direction"
        verb = {"moveactive": "Move", "movewindow": "Move", "resizeactive": "Resize"}[name]
        return f"{verb} the focused window ({direction})", f"Arguments: {detail}"

    if name == "fullscreen":
        mode = " ".join(parts)
        return ("Toggle fullscreen" if not mode or mode == "0" else f"Set fullscreen mode {mode}",
                f"Fullscreen mode: {mode or 'toggle'}")

    if name == "togglespecialworkspace":
        target = " ".join(parts)
        return f"Show or hide special workspace {target}".strip(), f"Workspace: {target or 'default'}"

    label = _DISPATCHER_LABELS.get(name)
    if label:
        return label, f"Hyprland dispatcher: {name} · Arguments: {detail}"
    return f"Run Hyprland action: {name or 'unknown'}", f"Raw dispatcher: {name or '(empty)'} · Arguments: {detail}"

def _run_hyprctl(*args: str) -> str:
    try:
        result = subprocess.run(
            ["hyprctl", *args], check=False, capture_output=True, text=True, timeout=5
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ModuleError(f"Could not run hyprctl: {error}") from error
    if result.returncode:
        raise ModuleError(result.stderr.strip() or "hyprctl command failed")
    return result.stdout


def _load_managed() -> list[dict[str, Any]]:
    if STATE_FILE.is_symlink():
        raise ModuleError("Refusing to read a symlinked keybind data file.")
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, json.JSONDecodeError) as error:
        raise ModuleError(f"Cannot read managed keybinds: {error}") from error
    if not isinstance(data, list):
        raise ModuleError("Managed keybind data is invalid")
    return data


def _save_managed(items: list[dict[str, Any]]) -> None:
    if STATE_FILE.is_symlink():
        raise ModuleError("Refusing to replace a symlinked keybind data file.")
    atomic_write(STATE_FILE, json.dumps(items, ensure_ascii=False, indent=2) + "\n")


def _write_generated(content: str) -> None:
    if GENERATED_FILE.is_symlink():
        raise ModuleError("Refusing to replace a symlinked generated keybind file.")
    atomic_write(GENERATED_FILE, content)

def _write_config(content: str) -> None:
    if MAIN_CONFIG.is_symlink():
        raise ModuleError("Refusing to replace a symlinked Hyprland config.")
    mode = MAIN_CONFIG.stat().st_mode & 0o777
    atomic_write(MAIN_CONFIG, content)
    os.chmod(MAIN_CONFIG, mode)



def _normalize_key(value: str) -> str:
    parts = [part.strip() for part in value.split("+") if part.strip()]
    if not parts:
        return ""
    modifiers = {part.upper() for part in parts[:-1]}
    order = ("SHIFT", "CAPS", "CTRL", "ALT", "MOD2", "MOD3", "SUPER", "MOD5")
    normalized = [modifier for modifier in order if modifier in modifiers]
    unknown = modifiers.difference(order)
    if unknown:
        normalized.extend(sorted(unknown))
    key = parts[-1]
    if len(key) == 1 or not key.upper().startswith(("XF86", "KP_")):
        key = key.upper()
    return " + ".join([*normalized, key])


def _validate(item: dict[str, Any]) -> dict[str, Any]:
    bind_id = str(item.get("id", "")).strip()
    key = _normalize_key(str(item.get("key", "")).strip())
    dispatcher = str(item.get("dispatcher", "")).strip()
    args = str(item.get("args", "")).strip()
    description = str(item.get("description", "")).strip()
    replaces_key = _normalize_key(str(item.get("replaces_key", "")).strip())
    submap = str(item.get("submap", "")).strip()
    submap_reset = str(item.get("submap_reset", "")).strip()
    lua_expression = str(item.get("lua_expression", "")).strip()
    flags = item.get("flags", {})
    if not isinstance(flags, dict):
        raise ModuleError("Bind flags must be an object")
    allowed_flags = {
        "locked", "release", "click", "drag", "long_press", "repeating",
        "non_consuming", "auto_consuming", "transparent", "ignore_mods",
        "mouse", "submap_universal", "dont_inhibit", "allow_input_capture", "device",
    }
    normalized_flags = {}
    for name, enabled in flags.items():
        if name not in allowed_flags:
            raise ModuleError(f"Unsupported bind flag: {name}")
        if name == "device":
            if not isinstance(enabled, dict):
                raise ModuleError("Device filter must be an object")
            device_list = enabled.get("list", [])
            inclusive = enabled.get("inclusive", True)
            if not isinstance(inclusive, bool) or not isinstance(device_list, list):
                raise ModuleError("Invalid device filter")
            if any(not isinstance(device, str) or not device or len(device) > 256 for device in device_list):
                raise ModuleError("Invalid input device name")
            normalized_flags[name] = {"inclusive": inclusive, "list": device_list}
            continue
        if not isinstance(enabled, bool):
            raise ModuleError(f"Bind flag must be boolean: {name}")
        if enabled:
            normalized_flags[name] = True
    if not ID_PATTERN.fullmatch(bind_id):
        raise ModuleError("ID must contain lowercase letters, digits and hyphens")
    if not KEY_PATTERN.fullmatch(key) or not any(char.isalnum() for char in key):
        raise ModuleError("Invalid shortcut syntax")
    if not re.fullmatch(r"[a-zA-Z0-9_.-]{1,96}", dispatcher):
        raise ModuleError("Invalid dispatcher name")
    if dispatcher == "custom" and not lua_expression:
        raise ModuleError("A custom action requires an advanced Lua expression")
    if len(args) > 4096 or "\\x00" in args:
        raise ModuleError("Dispatcher arguments are too long or invalid")
    if len(description) > 500:
        raise ModuleError("Description must be 500 characters or fewer")
    if len(submap) > 128 or "\\x00" in submap:
        raise ModuleError("Submap name is too long or invalid")
    if len(submap_reset) > 128 or "\\x00" in submap_reset:
        raise ModuleError("Submap reset target is too long or invalid")
    if len(lua_expression) > 8192 or "\\x00" in lua_expression:
        raise ModuleError("Lua expression is too long or invalid")
    if replaces_key and (
        not KEY_PATTERN.fullmatch(replaces_key)
        or not any(char.isalnum() for char in replaces_key)
    ):
        raise ModuleError("Invalid shortcut being replaced")
    action_kind = str(item.get("action_kind", "dispatcher"))
    source_backup = item.get("source_backup") or {}
    if not isinstance(source_backup, dict):
        raise ModuleError("Source backup metadata is invalid")
    return {
        "id": bind_id, "key": key, "dispatcher": dispatcher,
        "args": args, "description": description, "replaces_key": replaces_key,
        "submap": submap, "submap_reset": submap_reset,
        "flags": normalized_flags, "lua_expression": lua_expression,
        "action_kind": action_kind,
        "source_backup": dict(source_backup) if source_backup else {},
    }


def _lua_quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _action_expression(item: dict[str, Any]) -> str:
    expression = str(item.get("lua_expression", "")).strip()
    if expression:
        return expression
    dispatcher = item["dispatcher"]
    args = item.get("args", "")
    legacy = {
        "killactive": "hl.dsp.window.close()",
        "forcekillactive": "hl.dsp.window.close()",
        "closewindow": "hl.dsp.window.close()",
        "togglefloating": 'hl.dsp.window.float({ action = "toggle" })',
        "setfloating": 'hl.dsp.window.float({ action = "enable" })',
        "settiled": 'hl.dsp.window.float({ action = "disable" })',
        "fullscreen": "hl.dsp.window.fullscreen()",
        "fakefullscreen": "hl.dsp.window.fullscreen()",
        "pseudo": "hl.dsp.window.pseudo()",
        "exit": "hl.dsp.exit()",
        "exec": f"hl.dsp.exec_cmd({_lua_quote(args)})",
        "execr": f"hl.dsp.exec_raw({_lua_quote(args)})",
    }
    if dispatcher in legacy:
        return legacy[dispatcher]
    if dispatcher == "exec_cmd":
        return f"hl.dsp.exec_cmd({_lua_quote(args)})"
    if dispatcher == "exec_raw":
        return f"hl.dsp.exec_raw({_lua_quote(args)})"
    if not re.fullmatch(r"[A-Za-z0-9_.]+", dispatcher):
        raise ModuleError(f"Unsupported dispatcher path: {dispatcher}")
    if not args:
        return f"hl.dsp.{dispatcher}()"
    if (
        args.startswith(("{", '"', "'", "function"))
        or args in ("true", "false", "nil")
        or re.fullmatch(r"-?\d+(?:\.\d+)?", args)
    ):
        lua_args = args
    else:
        lua_args = _lua_quote(args)
    return f"hl.dsp.{dispatcher}({lua_args})"


def _render(items: list[dict[str, Any]]) -> str:
    lines = ["-- Generated by HyprDesk Visual Keybind Manager. Do not edit by hand."]
    groups: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        groups.setdefault(str(item.get("submap", "")), []).append(item)

    def render_bind(item: dict[str, Any], indent: str = "") -> None:
        key = _lua_quote(item["key"])
        unbind = _lua_quote(item.get("replaces_key") or item["key"])
        expression = _action_expression(item)
        flags = dict(item.get("flags", {}))
        if item.get("description"):
            flags["description"] = item["description"]
        flag_fields = []
        for name, value in flags.items():
            if name == "device" and isinstance(value, dict):
                devices = ", ".join(_lua_quote(device) for device in value.get("list", []))
                flag_fields.append(
                    f"device = {{ inclusive = {'true' if value.get('inclusive', True) else 'false'}, list = {{ {devices} }} }}"
                )
            else:
                flag_fields.append(
                    f"{name} = {'true' if value is True else _lua_quote(str(value))}"
                )
        flag_table = ", { " + ", ".join(flag_fields) + " }" if flag_fields else ""
        lines.append(f"{indent}hl.unbind({unbind})")
        if item["key"] != (item.get("replaces_key") or item["key"]):
            lines.append(f"{indent}hl.unbind({key})")
        lines.append(f"{indent}hl.bind({key}, {expression}{flag_table})")

    for item in groups.get("", []):
        render_bind(item)
    for submap, binds in groups.items():
        if not submap:
            continue
        reset_target = str(binds[0].get("submap_reset", ""))
        reset_arg = f", {_lua_quote(reset_target)}" if reset_target else ""
        lines.append(f"hl.define_submap({_lua_quote(submap)}{reset_arg}, function()")
        for item in binds:
            render_bind(item, "    ")
        lines.append("end)")
    lines.append("")
    return "\n".join(lines)


def _normalize_submap_resets(items: list[dict[str, Any]], preferred_id: str = "") -> None:
    groups: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        submap = str(item.get("submap", ""))
        if submap:
            groups.setdefault(submap, []).append(item)
    for binds in groups.values():
        preferred = next((bind for bind in binds if bind.get("id") == preferred_id), binds[0])
        reset_target = str(preferred.get("submap_reset", ""))
        for bind in binds:
            bind["submap_reset"] = reset_target


def _update_import(add: bool) -> str | None:
    if not MAIN_CONFIG.is_file():
        raise ModuleError(f"Hyprland Lua config not found: {MAIN_CONFIG}")
    if MAIN_CONFIG.is_symlink():
        raise ModuleError("Refusing to replace a symlinked Hyprland config.")
    original = MAIN_CONFIG.read_text(encoding="utf-8")
    lines = original.splitlines()
    starts, ends = lines.count(BEGIN_MARKER), lines.count(END_MARKER)
    if starts != ends or starts > 1:
        raise ModuleError("HyprDesk import markers are duplicated or incomplete; config left untouched")
    if starts:
        start, end = lines.index(BEGIN_MARKER), lines.index(END_MARKER)
        if start >= end:
            raise ModuleError("HyprDesk import markers are out of order; config left untouched")
        del lines[start:end + 1]
    if add:
        load_line = "dofile(" + json.dumps(str(GENERATED_FILE)) + ")"
        if load_line in lines:
            raise ModuleError("An unmanaged import already exists; config left untouched")
        if lines and lines[-1].strip():
            lines.append("")
        lines.extend([BEGIN_MARKER, load_line, END_MARKER])
    updated = "\n".join(lines) + ("\n" if lines else "")
    _write_config(updated)
    return original


def install() -> None:
    if not shutil_which("hyprctl"):
        raise ModuleError("hyprctl is required")
    _run_hyprctl("version")
    APP_CONFIG.mkdir(parents=True, exist_ok=True)
    already_installed = MAIN_CONFIG.is_file() and BEGIN_MARKER in MAIN_CONFIG.read_text(encoding="utf-8")
    if GENERATED_FILE.is_symlink():
        raise ModuleError("Refusing to replace a symlinked generated keybind file.")
    if GENERATED_FILE.exists() and not already_installed:
        existing_generated = GENERATED_FILE.read_text(encoding="utf-8")
        if not existing_generated.startswith("-- Generated by HyprDesk Visual Keybind Manager."):
            raise ModuleError(f"Refusing to overwrite an unmanaged file: {GENERATED_FILE}")
    previous_generated = GENERATED_FILE.read_text(encoding="utf-8") if GENERATED_FILE.exists() else None
    items = _load_managed()
    active = _active_binds()
    managed_pairs = {(item["key"].upper(), item.get("submap", "")) for item in items}
    for item in items:
        checked_keys = {item["key"].upper()}
        if item.get("replaces_key"):
            checked_keys.add(item["replaces_key"].upper())
        collisions = [
            bind for bind in active
            if str(bind.get("key", "")).upper() in checked_keys
            and str(bind.get("submap", "")) == item.get("submap", "")
        ]
        unmanaged_submap_collisions = [
            bind for bind in collisions
            if bind.get("submap")
            and (str(bind.get("key", "")).upper(), str(bind.get("submap", ""))) not in managed_pairs
        ]
        if unmanaged_submap_collisions:
            raise ModuleError(
                f"Cannot activate {item['key']}: the submap contains bindings that were not migrated."
            )
    _write_generated(_render(items))
    try:
        original = _update_import(True)
        _run_hyprctl("reload")
    except ModuleError:
        if "original" in locals():
            _write_config(original or "")
        if previous_generated is None:
            GENERATED_FILE.unlink(missing_ok=True)
        else:
            _write_generated(previous_generated)
        raise


def uninstall() -> None:
    if not MAIN_CONFIG.is_file():
        raise ModuleError(f"Hyprland Lua config not found: {MAIN_CONFIG}")
    if BEGIN_MARKER not in MAIN_CONFIG.read_text(encoding="utf-8"):
        raise ModuleError("No managed keybind import was found; refusing to remove unowned files.")
    if GENERATED_FILE.is_symlink():
        raise ModuleError("Refusing to remove a symlinked generated keybind file.")
    original = _update_import(False)
    try:
        _run_hyprctl("reload")
    except ModuleError:
        _write_config(original or "")
        raise
    GENERATED_FILE.unlink(missing_ok=True)


def shutil_which(command: str) -> str | None:
    from shutil import which
    return which(command)


def _active_binds() -> list[dict[str, Any]]:
    raw = _run_hyprctl("binds", "-j")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as error:
        raise ModuleError(f"Hyprland returned invalid bind data: {error}") from error
    if not isinstance(data, list):
        raise ModuleError("Hyprland bind response is not a list")

    source_index = scan_lua_keybinds(GENERATED_FILE.parent)
    for source_key, source_items in scan_lua_keybinds(MAIN_CONFIG.parent).items():
        source_index.setdefault(source_key, []).extend(source_items)
    result = []
    for index, bind in enumerate(data):
        if not isinstance(bind, dict):
            continue
        raw_key = str(bind.get("key", "") or "")
        if not raw_key and bind.get("keycode") is not None:
            raw_key = f"code:{bind.get('keycode')}"
        if not raw_key and bind.get("catchall"):
            raw_key = "catchall"
        mask = bind.get("modmask", 0)
        modifiers = []
        if isinstance(mask, int):
            for bit, name in ((1, "SHIFT"), (2, "CAPS"), (4, "CTRL"), (8, "ALT"),
                              (16, "MOD2"), (32, "MOD3"), (64, "SUPER"), (128, "MOD5")):
                if mask & bit:
                    modifiers.append(name)
        shortcut = " + ".join([*modifiers, raw_key]) if modifiers else raw_key
        source_candidates = source_index.get(shortcut.casefold(), [])
        source = source_candidates.pop(0) if source_candidates else {}
        dispatcher = source.get("dispatcher", str(bind.get("dispatcher", "")))
        args = source.get("args", str(bind.get("arg", "")))
        description = str(bind.get("description", "") or source.get("source_description", ""))
        flags = source.get("flags", {})
        if not flags:
            for name in (
                "locked", "release", "click", "drag", "long_press", "repeating",
                "non_consuming", "auto_consuming", "transparent", "ignore_mods",
                "mouse", "submap_universal", "dont_inhibit", "allow_input_capture",
            ):
                raw_flag = bind.get(name)
                if isinstance(raw_flag, bool) and raw_flag:
                    flags[name] = True
        result.append({
            "id": f"active-{index}",
            "key": shortcut,
            "key_raw": raw_key,
            "modmask": mask,
            "dispatcher": dispatcher,
            "args": args,
            "lua_ref": str(bind.get("arg", "")) if not source else "",
            "lua_expression": source.get("lua_expression", ""),
            "action_kind": source.get("action_kind", "unknown"),
            "flags": flags,
            "submap": str(bind.get("submap", "")),
            "description": description,
            "source_file": source.get("source_file", ""),
            "source_line": source.get("source_line", 0),
            "managed_by_hyprdesk": source.get("source_file", "") == str(GENERATED_FILE),
            "submap_reset": source.get("submap_resets", {}).get(str(bind.get("submap", "")), ""),
            "source_expression": source.get("source_expression", ""),
            "callback_actions": source.get("callback_actions", []),
            "source_resolved": bool(source.get("source_resolved", False)),
            "source": "Hyprland",
            "managed": False,
        })
    return result


def integration_installed() -> bool:
    return MAIN_CONFIG.is_file() and BEGIN_MARKER in MAIN_CONFIG.read_text(encoding="utf-8")


def list_keybinds() -> list[dict[str, Any]]:
    installed = integration_installed()
    managed = [
        {**item, "source": "HyprDesk" if installed else "HyprDesk (inactive)",
         "managed": True, "active": installed}
        for item in _load_managed()
    ]
    active = [
        item for item in _active_binds()
        if not item.get("managed_by_hyprdesk")
    ]
    managed_keys = {(item["key"].upper(), item.get("submap", "")) for item in managed}
    for item in active:
        item["conflict"] = (item["key"].upper(), item.get("submap", "")) in managed_keys
    return active + managed


def add_keybind(item: dict[str, Any], allow_conflict: bool = False) -> None:
    validated = _validate(item)
    items = _load_managed()
    if any(existing["id"] == validated["id"] for existing in items):
        raise ModuleError(f"Keybind ID already exists: {validated['id']}")
    if any(
        existing["key"].upper() == validated["key"].upper()
        and existing.get("submap", "") == validated["submap"]
        for existing in items
    ):
        raise ModuleError(f"Shortcut already managed by HyprDesk: {validated['key']}")
    if validated["replaces_key"] and not allow_conflict:
        raise ModuleError("Replacing an existing shortcut requires explicit confirmation.")
    if validated["replaces_key"] and any(
        existing.get("replaces_key", "").upper() == validated["replaces_key"].upper()
        and existing.get("submap", "") == validated["submap"]
        for existing in items
    ):
        raise ModuleError(f"Original shortcut is already replaced: {validated['replaces_key']}")
    active = _active_binds()
    selected_source = next(
        (
            bind for bind in active
            if validated["replaces_key"]
            and str(bind.get("key", "")).upper() == validated["replaces_key"].upper()
            and str(bind.get("submap", "")) == str(item.get("source_submap", validated["submap"]))
        ),
        None,
    )
    if selected_source and not selected_source.get("submap") and validated["submap"]:
        raise ModuleError("Moving a global shortcut into a submap is not safe to automate. Create a separate submap entry instead.")
    submap_names = {validated["submap"]} if validated["submap"] else set()
    if selected_source and selected_source.get("submap"):
        submap_names.add(str(selected_source["submap"]))
    source_submap_binds = [
        bind for bind in active
        if bind.get("submap") in submap_names
        and not bind.get("managed_by_hyprdesk")
    ]
    promoted = []
    if source_submap_binds:
        keys = [(str(bind.get("submap", "")), str(bind.get("key", "")).upper()) for bind in source_submap_binds]
        if len(keys) != len(set(keys)):
            raise ModuleError("This submap contains multiple actions on the same key and cannot be migrated without changing behavior.")
        if any(bind.get("submap_reset") == "__dynamic__" for bind in source_submap_binds):
            raise ModuleError("This submap uses a dynamic reset target that cannot be preserved safely.")
        if any(
            not bind.get("source_resolved")
            or bind.get("action_kind") not in ("command", "dispatcher")
            or not str(bind.get("lua_expression", "")).startswith("hl.dsp.")
            for bind in source_submap_binds
        ):
            raise ModuleError("This submap contains a custom Lua callback or unresolved action. It must be reviewed manually before safe visual migration.")
        target_found = False
        for index, bind in enumerate(source_submap_binds):
            source_key = str(bind.get("key", ""))
            source_map = str(bind.get("submap", ""))
            slug = re.sub(r"[^a-z0-9]+", "-", (source_map + "-" + source_key).lower()).strip("-")[:28] or "key"
            bind_id = f"submap-{index}-{slug}"
            if validated["replaces_key"] and source_key.upper() == validated["replaces_key"].upper() and source_map == str((selected_source or {}).get("submap", "")):
                backup = {
                    "key": source_key,
                    "dispatcher": bind["dispatcher"],
                    "args": bind.get("args", ""),
                    "description": bind.get("description", ""),
                    "submap": source_map,
                    "submap_reset": bind.get("submap_reset", ""),
                    "flags": {
                        name: value for name, value in bind.get("flags", {}).items()
                        if name != "description"
                    },
                    "action_kind": bind.get("action_kind", "dispatcher"),
                }
                promoted.append({
                    **validated, "id": bind_id, "replaces_key": source_key,
                    "source_backup": backup,
                })
                target_found = True
            else:
                backup = {
                    "key": source_key,
                    "dispatcher": bind["dispatcher"],
                    "args": bind.get("args", ""),
                    "description": bind.get("description", ""),
                    "submap": source_map,
                    "submap_reset": bind.get("submap_reset", ""),
                    "flags": {
                        name: value for name, value in bind.get("flags", {}).items()
                        if name != "description"
                    },
                    "action_kind": bind.get("action_kind", "dispatcher"),
                }
                preserved = _validate({
                    "id": bind_id,
                    **backup,
                })
                preserved["source_backup"] = backup
                promoted.append(preserved)
        if validated["replaces_key"] and selected_source and selected_source.get("submap") and not target_found:
            raise ModuleError("The selected shortcut was not found in its reported submap.")
        if not validated["replaces_key"]:
            promoted.append(validated)
    collisions = [
        bind for bind in active
        if str(bind.get("key", "")).upper() == validated["key"].upper()
        and str(bind.get("submap", "")) == validated["submap"]
        and not (
            validated["replaces_key"]
            and str(bind.get("key", "")).upper() == validated["replaces_key"].upper()
        )
    ]
    replaced = [
        bind for bind in active
        if validated["replaces_key"]
        and str(bind.get("key", "")).upper() == validated["replaces_key"].upper()
        and str(bind.get("submap", "")) == str((selected_source or {}).get("submap", validated["submap"]))
    ]
    if any(str(bind.get("submap", "")) for bind in [*collisions, *replaced]) and not promoted:
        raise ModuleError("Submap shortcut could not be migrated safely.")
    if (
        validated["replaces_key"] and len(replaced) > 1 and not promoted
        and not validated["lua_expression"].startswith("function")
    ):
        raise ModuleError(
            "This key triggers multiple source actions. Use one custom Lua callback that explicitly reproduces the actions before overriding."
        )
    if collisions and not allow_conflict:
        raise ModuleError(
            f"Shortcut conflicts with an existing Hyprland binding ({collisions[0].get('dispatcher', 'unknown')}). "
            "Use the explicit override option to shadow it without editing the original config."
        )
    new_items = promoted if promoted else [validated]
    existing_ids = {existing["id"] for existing in items}
    if any(entry["id"] in existing_ids for entry in new_items):
        raise ModuleError("A migrated shortcut ID already exists in HyprDesk.")
    existing_pairs = {
        (existing["key"].upper(), existing.get("submap", ""))
        for existing in items
    }
    new_pairs = [(entry["key"].upper(), entry.get("submap", "")) for entry in new_items]
    if len(new_pairs) != len(set(new_pairs)) or any(pair in existing_pairs for pair in new_pairs):
        raise ModuleError("The migrated submap would contain duplicate shortcuts.")
    items.extend(new_items)
    _normalize_submap_resets(items)
    _save_managed(items)
    _write_generated(_render(items))
    if MAIN_CONFIG.is_file() and BEGIN_MARKER in MAIN_CONFIG.read_text(encoding="utf-8"):
        try:
            _run_hyprctl("reload")
        except ModuleError:
            items.pop()
            _save_managed(items)
            _write_generated(_render(items))
            raise


def update_keybind(bind_id: str, item: dict[str, Any], allow_conflict: bool = False) -> None:
    items = _load_managed()
    index = next((i for i, current in enumerate(items) if current["id"] == bind_id), None)
    if index is None:
        raise ModuleError(f"Unknown managed keybind: {bind_id}")
    if "replaces_key" not in item:
        item = {**item, "replaces_key": items[index].get("replaces_key", "")}
    if "source_backup" not in item:
        item = {**item, "source_backup": items[index].get("source_backup", {})}
    validated = _validate({**item, "id": bind_id})
    if any(
        i != index and current["key"].upper() == validated["key"].upper()
        and current.get("submap", "") == validated["submap"]
        for i, current in enumerate(items)
    ):
        raise ModuleError(f"Shortcut already managed by HyprDesk: {validated['key']}")
    if validated["replaces_key"] and any(
        i != index and current.get("replaces_key", "").upper() == validated["replaces_key"].upper()
        and current.get("submap", "") == validated["submap"]
        for i, current in enumerate(items)
    ):
        raise ModuleError(f"Original shortcut is already replaced: {validated['replaces_key']}")
    previous = items[index]
    active = _active_binds()
    collisions = [
        bind for bind in active
        if str(bind.get("key", "")).upper() == validated["key"].upper()
        and str(bind.get("submap", "")) == validated["submap"]
        and not (
            bind.get("managed_by_hyprdesk")
            and str(bind.get("key", "")).upper() == previous["key"].upper()
        )
    ]
    if validated["submap"] and any(
        bind.get("submap") == validated["submap"] and not bind.get("managed_by_hyprdesk")
        for bind in active
    ):
        raise ModuleError(
            "This submap already contains source-owned bindings. HyprDesk will not redefine it and risk removing those bindings."
        )
    replaced = [
        bind for bind in active
        if validated["replaces_key"]
        and str(bind.get("key", "")).upper() == validated["replaces_key"].upper()
        and str(bind.get("submap", "")) == validated["submap"]
    ]
    if any(str(bind.get("submap", "")) for bind in [*collisions, *replaced]):
        raise ModuleError("Submap shortcuts cannot be overridden safely; edit them in their original submap definition.")
    if collisions and validated["key"].upper() != previous["key"].upper() and not allow_conflict:
        raise ModuleError("Shortcut conflicts with an existing Hyprland binding; confirm an override to continue")
    if validated["submap"] and validated["submap"] != previous.get("submap", ""):
        destination_group = [
            current for i, current in enumerate(items)
            if i != index and current.get("submap", "") == validated["submap"]
        ]
        if destination_group:
            validated["submap_reset"] = destination_group[0].get("submap_reset", "")
    items[index] = validated
    _normalize_submap_resets(items, preferred_id=bind_id)
    _save_managed(items)
    _write_generated(_render(items))
    installed = integration_installed()
    if installed:
        try:
            _run_hyprctl("reload")
        except ModuleError:
            items[index] = previous
            _save_managed(items)
            _write_generated(_render(items))
            raise


def delete_keybind(bind_id: str) -> bool:
    items = _load_managed()
    index = next((i for i, current in enumerate(items) if current["id"] == bind_id), None)
    if index is None:
        raise ModuleError(f"Unknown managed keybind: {bind_id}")
    previous = items[index]
    source_backup = previous.get("source_backup", {})
    restored_source = bool(source_backup)
    if restored_source:
        restored = _validate({
            **source_backup,
            "id": bind_id,
            "replaces_key": "",
            "source_backup": {},
        })
        if any(
            i != index
            and current["key"].upper() == restored["key"].upper()
            and current.get("submap", "") == restored["submap"]
            for i, current in enumerate(items)
        ):
            raise ModuleError("Cannot restore the original shortcut because another managed shortcut now uses that key in the same submap.")
        updated = list(items)
        updated[index] = restored
    else:
        updated = [item for item in items if item["id"] != bind_id]
    _normalize_submap_resets(updated)
    _save_managed(updated)
    _write_generated(_render(updated))
    installed = integration_installed()
    if installed:
        try:
            _run_hyprctl("reload")
        except ModuleError:
            _save_managed(items)
            _write_generated(_render(items))
            raise
    return restored_source
