from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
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


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    os.chmod(temporary, 0o600)
    temporary.replace(path)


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
            result[module_id] = {
                "name": module.get("name", module_id),
                "description": module.get("description", ""),
                "category": module.get("category", "Other"),
                "version": str(module.get("version", "0.1.0")),
                "enabled": bool(entry.get("enabled", False)),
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
        substitutions = {"root": str(self.root), "module_dir": str(module["_manifest"].parent)}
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

    def install_all(self) -> None:
        for module_id, module in self.discover().items():
            if bool(module.get("enabled_by_default", False)):
                self.enable(module_id)

    def configure(self, module_id: str | None = None) -> Path:
        if module_id is not None and module_id not in self.discover():
            raise ModuleError(f"Unknown module: {module_id}")
        path = config_dir() / "modules" / f"{module_id}.toml" if module_id else settings_path()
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


def open_editor(path: Path) -> None:
    editor = os.environ.get("VISUAL") or os.environ.get("EDITOR")
    if editor:
        command = shlex.split(editor) + [str(path)]
    else:
        candidates = ("xdg-open", "gedit", "mousepad", "kate")
        executable = next((name for name in candidates if _which(name)), None)
        if executable is None:
            raise ModuleError("No text editor found; set EDITOR or VISUAL.")
        command = [executable, str(path)]
    subprocess.Popen(command, start_new_session=True)


def _which(command: str) -> str | None:
    from shutil import which
    return which(command)
