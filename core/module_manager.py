from __future__ import annotations

import json
import os
import shlex
import subprocess
import tempfile
import tomllib
from pathlib import Path
from typing import Any

APP_NAME = "hyprdesk"


def xdg_path(variable: str, fallback: str) -> Path:
    value = os.environ.get(variable)
    return Path(value).expanduser() if value else Path.home() / fallback


def config_dir() -> Path:
    return xdg_path("XDG_CONFIG_HOME", ".config") / APP_NAME


def state_dir() -> Path:
    return xdg_path("XDG_STATE_HOME", ".local/state") / APP_NAME


def settings_path() -> Path:
    return config_dir() / "settings.toml"


def state_path() -> Path:
    return state_dir() / "modules.json"


def module_settings_path(module_id: str) -> Path:
    return config_dir() / "modules" / f"{module_id}.toml"


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o600)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


class ModuleError(RuntimeError):
    pass


class ModuleManager:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.modules_dir = self.root / "modules"
        self._modules: dict[str, dict[str, Any]] | None = None

    def discover(self) -> dict[str, dict[str, Any]]:
        if self._modules is not None:
            return self._modules
        modules: dict[str, dict[str, Any]] = {}
        if self.modules_dir.exists():
            for manifest in sorted(self.modules_dir.glob("*/module.toml")):
                try:
                    data = tomllib.loads(manifest.read_text(encoding="utf-8"))
                except (OSError, tomllib.TOMLDecodeError) as error:
                    raise ModuleError(f"Invalid module manifest {manifest}: {error}") from error
                module_id = str(data.get("id", ""))
                if not module_id or module_id != manifest.parent.name:
                    raise ModuleError(f"Module id must match directory name: {manifest}")
                if module_id in modules:
                    raise ModuleError(f"Duplicate module id: {module_id}")
                data["_manifest"] = manifest
                modules[module_id] = data
        self._modules = modules
        return modules

    def _marker_path(self, module: dict[str, Any]) -> Path | None:
        marker = module.get("enabled_marker")
        if not marker:
            return None
        substitutions = {
            "root": str(self.root),
            "module_dir": str(module["_manifest"].parent),
            "state": str(xdg_path("XDG_STATE_HOME", ".local/state")),
        }
        return Path(str(marker).format(**substitutions)).expanduser()

    def status(self) -> dict[str, dict[str, Any]]:
        try:
            saved = json.loads(state_path().read_text(encoding="utf-8"))
        except FileNotFoundError:
            saved = {}
        except (OSError, json.JSONDecodeError) as error:
            raise ModuleError(f"Cannot read module state: {error}") from error

        result: dict[str, dict[str, Any]] = {}
        for module_id, module in self.discover().items():
            entry = saved.get(module_id, {})
            marker = self._marker_path(module)
            enabled = bool(entry.get("enabled", False))
            if marker is not None and marker.exists():
                enabled = True
            result[module_id] = {
                "name": module.get("name", module_id),
                "description": module.get("description", ""),
                "category": module.get("category", "Other"),
                "version": str(module.get("version", "0.1.0")),
                "enabled": enabled,
                "has_settings": bool(module.get("settings")),
                "available": True,
            }
        return result

    def _save_state(self, module_id: str, enabled: bool) -> None:
        try:
            saved = json.loads(state_path().read_text(encoding="utf-8"))
        except FileNotFoundError:
            saved = {}
        except (OSError, json.JSONDecodeError) as error:
            raise ModuleError(f"Cannot update module state: {error}") from error
        saved[module_id] = {"enabled": enabled}
        atomic_write(state_path(), json.dumps(saved, indent=2, sort_keys=True) + "\n")

    def _run_action(self, module_id: str, action: str) -> None:
        module = self.discover().get(module_id)
        if module is None:
            raise ModuleError(f"Unknown module: {module_id}")
        command = module.get(action)
        if not isinstance(command, list) or not command:
            raise ModuleError(f"Module {module_id} does not define {action}")
        substitutions = {
            "root": str(self.root),
            "module_dir": str(module["_manifest"].parent),
            "state": str(xdg_path("XDG_STATE_HOME", ".local/state")),
        }
        args = [str(part).format(**substitutions) for part in command]
        try:
            completed = subprocess.run(args, cwd=self.root, check=False)
        except OSError as error:
            raise ModuleError(f"Could not run {action} for {module_id}: {error}") from error
        if completed.returncode != 0:
            raise ModuleError(f"{action} failed for {module_id} (exit {completed.returncode})")

    def enable(self, module_id: str) -> None:
        current = self.status().get(module_id)
        if current is None:
            raise ModuleError(f"Unknown module: {module_id}")
        if current["enabled"]:
            return
        self._run_action(module_id, "enable")
        self._save_state(module_id, True)

    def disable(self, module_id: str) -> None:
        current = self.status().get(module_id)
        if current is None:
            raise ModuleError(f"Unknown module: {module_id}")
        if not current["enabled"]:
            return
        self._run_action(module_id, "disable")
        self._save_state(module_id, False)

    def refresh(self, module_id: str) -> None:
        current = self.status().get(module_id)
        if current is None:
            raise ModuleError(f"Unknown module: {module_id}")
        if not current["enabled"]:
            self.enable(module_id)
            return
        self._run_action(module_id, "enable")

    def install_all(self) -> None:
        for module_id, module in self.discover().items():
            if bool(module.get("enabled_by_default", False)):
                self.refresh(module_id)

    def configure(self, module_id: str | None = None) -> Path:
        if module_id is not None and module_id not in self.discover():
            raise ModuleError(f"Unknown module: {module_id}")
        path = module_settings_path(module_id) if module_id else settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            template = (
                "# HyprDesk module settings\n"
                f'module = "{module_id}"\n'
                if module_id else
                "# HyprDesk global settings\n"
                'schema_version = 1\n\n[appearance]\n'
                'theme = "system"\n\n[behavior]\n'
                'confirm_module_changes = true\n'
            )
            atomic_write(path, template)
        return path

    def module_schema(self, module_id: str) -> list[dict[str, Any]]:
        module = self.discover().get(module_id)
        if module is None:
            raise ModuleError(f"Unknown module: {module_id}")
        schema = module.get("settings", [])
        if not isinstance(schema, list):
            raise ModuleError(f"Invalid settings schema for {module_id}")
        return schema

    def module_settings_payload(self, module_id: str) -> dict[str, Any]:
        schema = self.module_schema(module_id)
        values = self.load_module_settings(module_id)
        return {
            "id": module_id,
            "settings": [{**item, "value": values[item["key"]]} for item in schema],
        }

    def load_module_settings(self, module_id: str) -> dict[str, Any]:
        schema = self.module_schema(module_id)
        path = module_settings_path(module_id)
        try:
            loaded = tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        except (OSError, tomllib.TOMLDecodeError) as error:
            raise ModuleError(f"Cannot read {module_id} settings: {error}") from error
        stored = loaded.get("settings", {})
        if not isinstance(stored, dict):
            raise ModuleError(f"Invalid settings table for {module_id}")
        result: dict[str, Any] = {}
        for item in schema:
            key = str(item.get("key", ""))
            if not key:
                raise ModuleError(f"Invalid setting without a key in {module_id}")
            result[key] = stored.get(key, item.get("default"))
        return result

    def save_module_settings(self, module_id: str, values: dict[str, Any]) -> None:
        schema = self.module_schema(module_id)
        validated: dict[str, Any] = {}
        for item in schema:
            key = str(item.get("key", ""))
            kind = item.get("type")
            value = values.get(key, item.get("default"))
            if kind == "boolean":
                if not isinstance(value, bool):
                    raise ModuleError(f"{key} must be a boolean")
            elif kind == "integer":
                if isinstance(value, bool) or not isinstance(value, int):
                    raise ModuleError(f"{key} must be an integer")
                if value < int(item.get("min", value)) or value > int(item.get("max", value)):
                    raise ModuleError(f"{key} is outside the allowed range")
            elif kind == "choice":
                choices = item.get("choices", [])
                if value not in choices:
                    raise ModuleError(f"Unsupported value for {key}")
            elif kind == "string":
                if not isinstance(value, str):
                    raise ModuleError(f"{key} must be text")
            else:
                raise ModuleError(f"Unsupported setting type for {key}: {kind}")
            validated[key] = value

        lines = ["schema_version = 1", "", "[settings]"]
        for key, value in validated.items():
            if isinstance(value, bool):
                rendered = str(value).lower()
            elif isinstance(value, int):
                rendered = str(value)
            else:
                rendered = json.dumps(value, ensure_ascii=False)
            lines.append(f"{key} = {rendered}")
        atomic_write(module_settings_path(module_id), "\n".join(lines) + "\n")

    def update_module_settings(self, module_id: str, values: dict[str, Any]) -> None:
        path = module_settings_path(module_id)
        previous = path.read_text(encoding="utf-8") if path.exists() else None
        self.save_module_settings(module_id, values)
        if not self.status()[module_id]["enabled"]:
            return
        try:
            self._run_action(module_id, "enable")
        except ModuleError as error:
            if previous is None:
                path.unlink(missing_ok=True)
            else:
                atomic_write(path, previous)
            try:
                self._run_action(module_id, "enable")
            except ModuleError as rollback_error:
                raise ModuleError(
                    f"Settings could not be applied ({error}); restoring the previous module state also failed ({rollback_error})."
                ) from error
            raise ModuleError(f"Settings were not applied; previous settings were restored. {error}") from error


DEFAULT_SETTINGS = {
    "appearance": {"theme": "system", "accent_color": "blue", "compact_mode": False},
    "behavior": {"confirm_module_changes": True, "restore_previous_state_on_uninstall": True},
    "performance": {"start_background_services": False},
    "window": {"startup_mode": "floating"},
}


def load_global_settings() -> dict[str, dict[str, Any]]:
    path = settings_path()
    if not path.exists():
        return json.loads(json.dumps(DEFAULT_SETTINGS))
    try:
        loaded = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ModuleError(f"Cannot read global settings: {error}") from error
    result = json.loads(json.dumps(DEFAULT_SETTINGS))
    for section, values in result.items():
        if isinstance(loaded.get(section), dict):
            values.update({key: value for key, value in loaded[section].items() if key in values})
    # Older settings files may still request tiled mode; the app policy is always floating.
    result["window"]["startup_mode"] = "floating"
    return result


def save_global_settings(settings: dict[str, dict[str, Any]]) -> None:
    merged = json.loads(json.dumps(DEFAULT_SETTINGS))
    for section, values in merged.items():
        if isinstance(settings.get(section), dict):
            values.update({key: value for key, value in settings[section].items() if key in values})
    appearance = merged["appearance"]
    behavior = merged["behavior"]
    performance = merged["performance"]
    window = merged["window"]
    if appearance["theme"] not in ("system", "light", "dark"):
        raise ModuleError("Theme must be system, light or dark.")
    if appearance["accent_color"] not in ("blue", "purple", "green", "orange", "red"):
        raise ModuleError("Unsupported accent color.")
    # HyprDesk windows are always floating; keep the legacy key for config compatibility.
    window["startup_mode"] = "floating"
    lines = [
        "schema_version = 1", "",
        "[appearance]",
        f'theme = "{appearance["theme"]}"',
        f'accent_color = "{appearance["accent_color"]}"',
        f'compact_mode = {str(bool(appearance["compact_mode"])).lower()}',
        "",
        "[behavior]",
        f'confirm_module_changes = {str(bool(behavior["confirm_module_changes"])).lower()}',
        f'restore_previous_state_on_uninstall = {str(bool(behavior["restore_previous_state_on_uninstall"])).lower()}',
        "",
        "[performance]",
        f'start_background_services = {str(bool(performance["start_background_services"])).lower()}',
        "",
        "[window]",
        f'startup_mode = "{window["startup_mode"]}"',
        "",
    ]
    atomic_write(settings_path(), "\n".join(lines))


def open_editor(path: Path) -> None:
    editor = os.environ.get("VISUAL") or os.environ.get("EDITOR")
    if editor:
        command = shlex.split(editor) + [str(path)]
    else:
        from shutil import which
        executable = next((which(name) for name in ("xdg-open", "gedit", "mousepad", "kate") if which(name)), None)
        if executable is None:
            raise ModuleError("No text editor found; set EDITOR or VISUAL.")
        command = [executable, str(path)]
    subprocess.Popen(command, start_new_session=True)
