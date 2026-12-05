from __future__ import annotations

import os
import signal
import shutil
import subprocess
from pathlib import Path
from typing import Any

from module_manager import ModuleError


def _processes() -> list[dict[str, Any]]:
    try:
        result = subprocess.run(
            ["ps", "-eo", "pid=,uid=,pcpu=,pmem=,comm=", "--sort=-pcpu"],
            check=False, capture_output=True, text=True, timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ModuleError(f"Could not read process list: {error}") from error
    if result.returncode:
        raise ModuleError(result.stderr.strip() or "Could not read process list.")
    current_uid = os.getuid()
    rows = []
    for line in result.stdout.splitlines():
        parts = line.strip().split(None, 4)
        if len(parts) != 5:
            continue
        try:
            pid, uid = int(parts[0]), int(parts[1])
            cpu, memory = float(parts[2]), float(parts[3])
        except ValueError:
            continue
        if uid != current_uid:
            continue
        rows.append({"pid": pid, "cpu": cpu, "memory": memory, "command": parts[4]})
    return rows


def _memory() -> dict[str, int]:
    values = {}
    try:
        for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
            key, raw = line.split(":", 1)
            if key in {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"}:
                values[key] = int(raw.strip().split()[0]) * 1024
    except (OSError, ValueError, IndexError) as error:
        raise ModuleError(f"Could not read memory information: {error}") from error
    total = values.get("MemTotal", 0)
    available = values.get("MemAvailable", 0)
    swap_total = values.get("SwapTotal", 0)
    swap_free = values.get("SwapFree", 0)
    return {
        "total": total, "used": max(0, total - available),
        "available": available, "swap_total": swap_total,
        "swap_used": max(0, swap_total - swap_free),
    }


def _gpu(root: Path = Path("/sys/class/drm")) -> list[dict[str, Any]]:
    result = []
    for busy in root.glob("card*/device/gpu_busy_percent"):
        device = busy.parent
        item: dict[str, Any] = {"device": device.parent.name}
        try:
            value = int(busy.read_text(encoding="ascii").strip())
            item["busy_percent"] = max(0, min(100, value))
        except (OSError, ValueError):
            pass

        def read_number(path: Path) -> int | None:
            try:
                return int(path.read_text(encoding="ascii").strip())
            except (OSError, ValueError):
                return None

        for hwmon in (device / "hwmon").glob("hwmon*"):
            temperature = read_number(hwmon / "temp1_input")
            fan = read_number(hwmon / "fan1_input")
            power = read_number(hwmon / "power1_average")
            if temperature is not None:
                item["temperature_c"] = round(temperature / 1000, 1)
            if fan is not None:
                item["fan_rpm"] = fan
            if power is not None:
                item["power_w"] = round(power / 1_000_000, 1)
            break

        used = read_number(device / "mem_info_vram_used")
        total = read_number(device / "mem_info_vram_total")
        if used is not None:
            item["vram_used_mb"] = round(used / 1024**2)
        if total is not None:
            item["vram_total_mb"] = round(total / 1024**2)
        if len(item) > 1:
            result.append(item)
    return result


def collect_snapshot() -> dict[str, Any]:
    try:
        load = tuple(os.getloadavg())
    except OSError:
        load = ()
    try:
        disk = shutil.disk_usage(Path.home())
    except OSError as error:
        raise ModuleError(f"Could not read home filesystem usage: {error}") from error
    return {
        "memory": _memory(),
        "load_average": load,
        "disk": {"total": disk.total, "used": disk.used, "free": disk.free},
        "gpu": _gpu(),
        "processes": _processes(),
    }


def terminate_process(pid: int) -> str:
    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 1 or pid == os.getpid():
        raise ModuleError("Select a valid user process.")
    processes = {item["pid"]: item for item in _processes()}
    if pid not in processes:
        raise ModuleError("The process is no longer running under your user account.")
    try:
        owner = os.stat(f"/proc/{pid}").st_uid
        if owner != os.getuid():
            raise ModuleError("HyprDesk can only end processes owned by your user.")
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError as error:
        raise ModuleError("The process has already exited.") from error
    except PermissionError as error:
        raise ModuleError("Permission denied; no elevated privileges are attempted.") from error
    except OSError as error:
        raise ModuleError(f"Could not end process: {error}") from error
    return f"Termination signal sent to {processes[pid]['command']} (PID {pid})."
