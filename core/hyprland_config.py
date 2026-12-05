from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

from module_manager import ModuleError

CONFIG_PATH = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")).expanduser() / "hypr" / "hyprland.conf"
BACKUP_DIR = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")).expanduser() / "hyprdesk" / "hyprland-backups"


def read_config() -> str:
    try:
        return CONFIG_PATH.read_text(encoding="utf-8")
    except OSError as error:
        raise ModuleError(f"Cannot read {CONFIG_PATH}: {error}") from error


def list_backups() -> list[Path]:
    if not BACKUP_DIR.is_dir():
        return []
    return sorted(BACKUP_DIR.glob("hyprland.conf.*.bak"), reverse=True)


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, path.stat().st_mode & 0o777 if path.exists() else 0o600)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _hyprctl(*args: str) -> str:
    if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        raise ModuleError("Hyprland session is not available.")
    try:
        result = subprocess.run(["hyprctl", *args], capture_output=True, text=True, timeout=8)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ModuleError(f"Could not run hyprctl: {error}") from error
    output = (result.stdout + result.stderr).strip()
    if result.returncode:
        raise ModuleError(output or "Hyprland rejected the command.")
    return output


def config_errors() -> str:
    return _hyprctl("configerrors").strip()


def reload_config() -> str:
    return _hyprctl("reload").strip()


def save_config(content: str) -> Path:
    if not isinstance(content, str) or not content.strip():
        raise ModuleError("Refusing to save an empty Hyprland configuration.")
    if "\x00" in content:
        raise ModuleError("Configuration contains a NUL byte.")
    try:
        original = CONFIG_PATH.read_text(encoding="utf-8")
    except OSError as error:
        raise ModuleError(f"Cannot read current configuration: {error}") from error
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    backup = BACKUP_DIR / f"hyprland.conf.{datetime.now().strftime('%Y%m%d-%H%M%S-%f')}.bak"
    try:
        shutil.copy2(CONFIG_PATH, backup)
        _atomic_write(CONFIG_PATH, content)
        reload_config()
        errors = config_errors()
        normalized = errors.casefold()
        if errors and "no errors" not in normalized and "no config errors" not in normalized:
            raise ModuleError("Hyprland reported configuration errors:\n" + errors)
    except Exception as error:
        try:
            _atomic_write(CONFIG_PATH, original)
            reload_config()
        except Exception as rollback_error:
            raise ModuleError(
                f"Configuration update failed ({error}); automatic rollback also failed ({rollback_error}). "
                f"Original backup: {backup}"
            ) from rollback_error
        if isinstance(error, ModuleError):
            raise
        raise ModuleError(f"Configuration update was rolled back: {error}") from error
    return backup


def restore_backup(path: str) -> Path:
    candidate = Path(path).resolve()
    if candidate.parent != BACKUP_DIR.resolve() or not candidate.name.startswith("hyprland.conf.") or not candidate.name.endswith(".bak"):
        raise ModuleError("Invalid backup selection.")
    if not candidate.is_file():
        raise ModuleError("Selected backup no longer exists.")
    try:
        content = candidate.read_text(encoding="utf-8")
    except OSError as error:
        raise ModuleError(f"Cannot read backup: {error}") from error
    return save_config(content)
