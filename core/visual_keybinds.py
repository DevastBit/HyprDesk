from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from pathlib import Path
from typing import Any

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

    if name in ("exec", "execr"):
        command = parts[0] if parts else ""
        executable = Path(command).name.lower() if command else ""
        app = _APP_LABELS.get(executable)
        if app:
            action = f"Launch {app}"
            extra = " ".join(parts[1:])
            return action, f"Command: {raw_args}" + (f" · Extra arguments: {extra}" if extra else "")
        if command:
            return f"Run {Path(command).name}", f"Shell command: {raw_args}"
        return "Run a shell command", "No command was provided"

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


def _validate(item: dict[str, Any]) -> dict[str, str]:
    bind_id = str(item.get("id", "")).strip()
    key = _normalize_key(str(item.get("key", "")).strip())
    dispatcher = str(item.get("dispatcher", "")).strip()
    args = str(item.get("args", "")).strip()
    description = str(item.get("description", "")).strip()
    replaces_key = _normalize_key(str(item.get("replaces_key", "")).strip())
    if not ID_PATTERN.fullmatch(bind_id):
        raise ModuleError("ID must contain lowercase letters, digits and hyphens")
    if not KEY_PATTERN.fullmatch(key) or not any(char.isalnum() for char in key):
        raise ModuleError("Invalid shortcut syntax")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", dispatcher):
        raise ModuleError("Invalid dispatcher name")
    if len(args) > 1024 or "\x00" in args:
        raise ModuleError("Dispatcher arguments are too long or invalid")
    try:
        shlex.split(args)
    except ValueError as error:
        raise ModuleError(f"Invalid dispatcher argument quoting: {error}") from error
    if replaces_key and (
        not KEY_PATTERN.fullmatch(replaces_key)
        or not any(char.isalnum() for char in replaces_key)
    ):
        raise ModuleError("Invalid shortcut being replaced")
    if len(description) > 160:
        raise ModuleError("Description must be 160 characters or fewer")
    return {
        "id": bind_id, "key": key, "dispatcher": dispatcher,
        "args": args, "description": description, "replaces_key": replaces_key,
    }


def _render(items: list[dict[str, Any]]) -> str:
    lines = [
        "-- Generated by HyprDesk Visual Keybind Manager. Do not edit by hand.",
        "local managed = {",
    ]
    for item in items:
        if item["dispatcher"] in ("exec", "execr"):
            command = item["args"]
        else:
            command_parts = ["hyprctl", "dispatch", item["dispatcher"]]
            if item["args"]:
                command_parts.append(item["args"])
            command = shlex.join(command_parts)
        lua_string = json.dumps(command, ensure_ascii=False)
        key_string = json.dumps(item["key"], ensure_ascii=False)
        unbind_string = json.dumps(item.get("replaces_key") or item["key"], ensure_ascii=False)
        description_string = json.dumps(item.get("description", ""), ensure_ascii=False)
        lines.append(
            f"    {{ key = {key_string}, unbind = {unbind_string}, command = {lua_string}, description = {description_string} }},"
        )
    lines.extend([
        "}",
        "for _, item in ipairs(managed) do",
        "    hl.unbind(item.unbind)",
        "    if item.key ~= item.unbind then hl.unbind(item.key) end",
        "    hl.bind(item.key, function()",
        "        hl.dispatch(hl.dsp.exec_cmd(item.command))",
        "    end, { description = item.description })",
        "end",
        "",
    ])
    return "\n".join(lines)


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
    for item in items:
        checked_keys = {item["key"].upper()}
        if item.get("replaces_key"):
            checked_keys.add(item["replaces_key"].upper())
        collisions = [
            bind for bind in active
            if str(bind.get("key", "")).upper() in checked_keys
        ]
        if any(str(bind.get("submap", "")) for bind in collisions):
            raise ModuleError(
                f"Cannot activate {item['key']}: it now collides with a submap shortcut."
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
    result = []
    for index, bind in enumerate(data):
        if not isinstance(bind, dict):
            continue
        raw_key = str(bind.get("key", ""))
        mask = bind.get("modmask", 0)
        modifiers = []
        if isinstance(mask, int):
            for bit, name in ((1, "SHIFT"), (2, "CAPS"), (4, "CTRL"), (8, "ALT"),
                              (16, "MOD2"), (32, "MOD3"), (64, "SUPER"), (128, "MOD5")):
                if mask & bit:
                    modifiers.append(name)
        shortcut = " + ".join([*modifiers, raw_key]) if modifiers else raw_key
        result.append({
            "id": f"active-{index}",
            "key": shortcut,
            "key_raw": raw_key,
            "modmask": mask,
            "dispatcher": str(bind.get("dispatcher", "")),
            "args": "" if str(bind.get("dispatcher", "")) == "__lua" else str(bind.get("arg", "")),
            "lua_ref": str(bind.get("arg", "")) if str(bind.get("dispatcher", "")) == "__lua" else "",
            "submap": str(bind.get("submap", "")),
            "description": str(bind.get("description", "")),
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
         "managed": True, "submap": "", "active": installed}
        for item in _load_managed()
    ]
    active = _active_binds()
    managed_keys = {item["key"].upper() for item in managed}
    for item in active:
        item["conflict"] = item["key"].upper() in managed_keys
    return active + managed


def add_keybind(item: dict[str, Any], allow_conflict: bool = False) -> None:
    validated = _validate(item)
    items = _load_managed()
    if any(existing["id"] == validated["id"] for existing in items):
        raise ModuleError(f"Keybind ID already exists: {validated['id']}")
    if any(existing["key"].upper() == validated["key"].upper() for existing in items):
        raise ModuleError(f"Shortcut already managed by HyprDesk: {validated['key']}")
    if validated["replaces_key"] and not allow_conflict:
        raise ModuleError("Replacing an existing shortcut requires explicit confirmation.")
    if validated["replaces_key"] and any(
        existing.get("replaces_key", "").upper() == validated["replaces_key"].upper()
        for existing in items
    ):
        raise ModuleError(f"Original shortcut is already replaced: {validated['replaces_key']}")
    active = _active_binds()
    collisions = [bind for bind in active if str(bind.get("key", "")).upper() == validated["key"].upper().upper()]
    replaced = [
        bind for bind in active
        if validated["replaces_key"]
        and str(bind.get("key", "")).upper() == validated["replaces_key"].upper()
    ]
    if any(str(bind.get("submap", "")) for bind in [*collisions, *replaced]):
        raise ModuleError("Submap shortcuts cannot be overridden safely; edit them in their original submap definition.")
    if collisions and not allow_conflict:
        raise ModuleError(
            f"Shortcut conflicts with an existing Hyprland binding ({collisions[0].get('dispatcher', 'unknown')}). "
            "Use the explicit override option to shadow it without editing the original config."
        )
    items.append(validated)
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
    validated = _validate({**item, "id": bind_id})
    if any(i != index and current["key"].upper() == validated["key"].upper() for i, current in enumerate(items)):
        raise ModuleError(f"Shortcut already managed by HyprDesk: {validated['key']}")
    if validated["replaces_key"] and any(
        i != index and current.get("replaces_key", "").upper() == validated["replaces_key"].upper()
        for i, current in enumerate(items)
    ):
        raise ModuleError(f"Original shortcut is already replaced: {validated['replaces_key']}")
    previous = items[index]
    active = _active_binds()
    collisions = [
        bind for bind in active
        if str(bind.get("key", "")).upper() == validated["key"]
        and not (
            str(bind.get("dispatcher", "")) == "exec"
            and "hyprctl dispatch" in str(bind.get("args", ""))
            and str(bind.get("key", "")).upper() == previous["key"]
        )
    ]
    replaced = [
        bind for bind in active
        if validated["replaces_key"]
        and str(bind.get("key", "")).upper() == validated["replaces_key"].upper()
    ]
    if any(str(bind.get("submap", "")) for bind in [*collisions, *replaced]):
        raise ModuleError("Submap shortcuts cannot be overridden safely; edit them in their original submap definition.")
    if collisions and validated["key"].upper() != previous["key"].upper() and not allow_conflict:
        raise ModuleError("Shortcut conflicts with an existing Hyprland binding; confirm an override to continue")
    items[index] = validated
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


def delete_keybind(bind_id: str) -> None:
    items = _load_managed()
    updated = [item for item in items if item["id"] != bind_id]
    if len(updated) == len(items):
        raise ModuleError(f"Unknown managed keybind: {bind_id}")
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
