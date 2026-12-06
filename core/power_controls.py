from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from module_manager import ModuleError


def _run(args: list[str], timeout: int = 10) -> str:
    if not args or shutil.which(args[0]) is None:
        raise ModuleError(f"Required command is not installed: {args[0] if args else 'unknown'}")
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ModuleError(f"Could not run {args[0]}: {error}") from error
    output = (result.stdout + result.stderr).strip()
    if result.returncode:
        raise ModuleError(output or f"{args[0]} failed with exit status {result.returncode}")
    return result.stdout.strip()


def battery_status() -> list[dict[str, str]]:
    root = Path("/sys/class/power_supply")
    result = []
    if not root.is_dir():
        return result
    for device in sorted(root.iterdir()):
        try:
            kind = (device / "type").read_text(encoding="utf-8").strip()
            if kind not in ("Battery", "Mains", "USB", "USB_C"):
                continue
            values = {"name": device.name, "type": kind}
            for key in ("status", "capacity", "online", "model_name", "manufacturer"):
                path = device / key
                if path.is_file():
                    values[key] = path.read_text(encoding="utf-8").strip()
            result.append(values)
        except OSError:
            continue
    return result


def power_profile_status() -> str:
    return _run(["powerprofilesctl", "get"])


def set_power_profile(profile: str) -> None:
    if profile not in ("power-saver", "balanced", "performance"):
        raise ModuleError("Unsupported power profile.")
    _run(["powerprofilesctl", "set", profile])


def idle_service_status() -> dict[str, bool]:
    def query(action: str) -> bool:
        try:
            _run(["systemctl", "--user", action, "hypridle.service"])
            return True
        except ModuleError:
            return False
    return {"active": query("is-active"), "enabled": query("is-enabled")}


def set_idle_service(action: str) -> None:
    if action not in ("start", "stop", "enable", "disable"):
        raise ModuleError("Unsupported idle-service action.")
    _run(["systemctl", "--user", action, "hypridle.service"])


def lock_session() -> None:
    _run(["loginctl", "lock-session"])


def suspend_session() -> None:
    _run(["systemctl", "suspend"])
