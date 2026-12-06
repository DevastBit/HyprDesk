from __future__ import annotations

import shutil
import subprocess

from module_manager import ModuleError


def _run(args: list[str], timeout: int = 8) -> str:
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


def audio_status() -> dict[str, object]:
    output = _run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
    parts = output.split()
    try:
        volume = round(float(parts[1]) * 100)
    except (IndexError, ValueError) as error:
        raise ModuleError(f"Unrecognized wpctl volume response: {output}") from error
    return {"volume": max(0, min(100, volume)), "muted": "[MUTED]" in output}


def set_audio_volume(percent: int) -> None:
    if isinstance(percent, bool) or not isinstance(percent, int) or not 0 <= percent <= 150:
        raise ModuleError("Volume must be between 0 and 150 percent.")
    _run(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{percent / 100:.2f}"])


def toggle_audio_mute() -> None:
    _run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"])


def network_status() -> dict[str, object]:
    radio = _run(["nmcli", "radio", "wifi"]).strip().lower()
    devices = _run(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"])
    return {"wifi_enabled": radio == "enabled", "devices": devices.splitlines() if devices else []}


def set_wifi_enabled(enabled: bool) -> None:
    if not isinstance(enabled, bool):
        raise ModuleError("Wi-Fi state must be boolean.")
    _run(["nmcli", "radio", "wifi", "on" if enabled else "off"])


def bluetooth_status() -> dict[str, object]:
    output = _run(["bluetoothctl", "show"])
    powered = next((line.split(":", 1)[1].strip().lower() for line in output.splitlines()
                    if line.strip().startswith("Powered:")), "no")
    return {"powered": powered == "yes", "details": output}


def set_bluetooth_enabled(enabled: bool) -> None:
    if not isinstance(enabled, bool):
        raise ModuleError("Bluetooth state must be boolean.")
    _run(["bluetoothctl", "power", "on" if enabled else "off"])
