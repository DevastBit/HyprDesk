from __future__ import annotations

import json
import os
import re
import signal
import shutil
import subprocess
import time
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any

from module_manager import ModuleError

PROC = Path("/proc")
SYS = Path("/sys")
DESKTOP_DIRS = (Path.home()/".local/share/applications", Path("/usr/share/applications"),
                Path("/usr/local/share/applications"), Path.home()/".local/share/flatpak/exports/share/applications",
                Path("/var/lib/flatpak/exports/share/applications"))


def _read(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return default


@lru_cache(maxsize=1)
def _desktop_apps() -> dict[str, dict[str, str]]:
    apps = {}
    for directory in DESKTOP_DIRS:
        try:
            for file in directory.rglob("*.desktop"):
                data, active = {}, False
                for line in _read(file).splitlines():
                    line = line.strip()
                    if line.startswith("["):
                        active = line == "[Desktop Entry]"
                    elif active and "=" in line and not line.startswith("#"):
                        key, value = line.split("=", 1)
                        data[key] = value
                if data.get("NoDisplay", "false").lower() == "true" or not data.get("Icon"):
                    continue
                item = {"name": data.get("Name", file.stem), "icon": data["Icon"],
                        "desktop_file": str(file)}
                keys = {file.stem.casefold(), item["name"].casefold()}
                keys.update(x.casefold() for x in re.findall(r"[A-Za-z0-9_.+-]+", data.get("Exec", "")))
                keys.update(x.casefold() for x in (data.get("StartupWMClass", ""), data.get("TryExec", "")) if x)
                for key in keys:
                    apps.setdefault(key, item)
        except OSError:
            pass
    return apps


def _processes() -> list[dict[str, Any]]:
    apps, rows, uid = _desktop_apps(), [], os.getuid()
    try:
        entries = list(PROC.iterdir())
    except OSError as error:
        raise ModuleError(f"Could not read process list: {error}") from error
    page_size = os.sysconf("SC_PAGE_SIZE")
    for entry in entries:
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        status = _read(entry / "status")
        uid_line = next((x for x in status.splitlines() if x.startswith("Uid:")), "")
        try:
            if int(uid_line.split()[1]) != uid:
                continue
        except (ValueError, IndexError):
            continue
        stat = _read(entry / "stat")
        try:
            tail = stat[stat.rfind(")") + 2:].split()
            ticks, start, rss, state = int(tail[11])+int(tail[12]), int(tail[19]), int(tail[21]), tail[0]
            ppid, priority, nice, threads = int(tail[1]), int(tail[15]), int(tail[16]), int(tail[17])
        except (ValueError, IndexError):
            continue
        comm = _read(entry / "comm", "process")
        cmdline = _read(entry / "cmdline").replace("\x00", " ").strip() or comm
        try:
            exe = str((entry / "exe").resolve())
        except OSError:
            exe = ""
        executable = Path(exe).name if exe else comm
        candidates = (comm.casefold(), executable.casefold(), Path(exe).stem.casefold())
        app = next((apps[k] for k in candidates if k in apps), None)
        if app is None:
            aliases = [(key, value) for key, value in apps.items()
                       if len(key) >= 5 and any(key in candidate or candidate in key for candidate in candidates if len(candidate) >= 4)]
            if aliases:
                app = max(aliases, key=lambda pair: len(pair[0]))[1]
        io = {}
        for line in _read(entry / "io").splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                try: io[k] = int(v.strip())
                except ValueError: pass
        try: fds = len(list((entry / "fd").iterdir()))
        except OSError: fds = 0
        rows.append({"pid":pid, "uid":uid, "command":comm,
            "name":app["name"] if app else comm, "icon":app["icon"] if app else "application-x-executable",
            "desktop_file":app["desktop_file"] if app else "", "cpu_ticks":ticks, "start_ticks":start,
            "ppid":ppid, "priority":priority, "nice":nice, "threads":threads,
            "memory_bytes":max(0,rss)*page_size, "state":state, "executable":exe, "cmdline":cmdline,
            "read_bytes":io.get("read_bytes",0), "write_bytes":io.get("write_bytes",0), "fd_count":fds})
    rows.sort(key=lambda x:x["cpu_ticks"], reverse=True)
    return rows


def _memory() -> dict[str, int]:
    v = {}
    for line in _read(PROC/"meminfo").splitlines():
        if ":" not in line: continue
        k, raw = line.split(":",1)
        try: v[k] = int(raw.strip().split()[0])*1024
        except (ValueError,IndexError): pass
    total, avail = v.get("MemTotal",0), v.get("MemAvailable",0)
    swap, swap_free = v.get("SwapTotal",0), v.get("SwapFree",0)
    return {"total":total,"used":max(0,total-avail),"available":avail,"free":v.get("MemFree",0),
            "buffers":v.get("Buffers",0),"cached":v.get("Cached",0)+v.get("SReclaimable",0),
            "swap_total":swap,"swap_used":max(0,swap-swap_free),"swap_free":swap_free,
            "dirty":v.get("Dirty",0),"writeback":v.get("Writeback",0)}


def _cpu() -> dict[str, Any]:
    result = {"usage_percent":None,"total_ticks":0,"idle_ticks":0,"cores":[],"logical_cores":os.cpu_count() or 0,"model":"","frequencies_mhz":[]}
    for line in _read(PROC/"stat").splitlines():
        if not line.startswith("cpu"): break
        p=line.split()
        try: values=[int(x) for x in p[1:]]
        except ValueError: continue
        idle=values[3]+(values[4] if len(values)>4 else 0)
        total=sum(values)
        if p[0]=="cpu":
            result["usage_percent"]=round(100*(total-idle)/total,1) if total else 0
            result["total_ticks"], result["idle_ticks"] = total, idle
        else:
            result["cores"].append({"core":p[0],"total_ticks":total,"idle_ticks":idle})
    for line in _read(PROC/"cpuinfo").splitlines():
        if line.lower().startswith(("model name","hardware")) and ":" in line:
            result["model"]=line.split(":",1)[1].strip()
            break
    for p in SYS.glob("devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq"):
        try: result["frequencies_mhz"].append(round(int(_read(p))/1000))
        except ValueError: pass
    return result

def _gpu(root: Path = SYS/"class/drm") -> list[dict[str, Any]]:
    result=[]
    for busy in root.glob("card*/device/gpu_busy_percent"):
        device=busy.parent; item={"device":device.parent.name,"thermal_sensors":[]}
        def number(p):
            try: return int(_read(p))
            except ValueError: return None
        value=number(busy)
        if value is not None: item["busy_percent"]=max(0,min(100,value))
        for hwmon in (device/"hwmon").glob("hwmon*"):
            chip=_read(hwmon/"name",hwmon.name)
            for path in hwmon.glob("temp*_input"):
                value=number(path)
                if value is None: continue
                label=_read(path.with_name(path.name.replace("_input","_label")),path.stem)
                sensor={"chip":chip,"label":label,"temperature_c":round(value/1000,1)}
                item["thermal_sensors"].append(sensor)
                normalized=label.casefold().replace(" ","")
                if "hotspot" in normalized or "junction" in normalized:
                    item["hotspot_c"]=sensor["temperature_c"]
                elif "mem" in normalized:
                    item["memory_temperature_c"]=sensor["temperature_c"]
                elif "edge" in normalized or "gpu" in normalized or "temp1" in path.name:
                    item.setdefault("temperature_c",sensor["temperature_c"])
            for path in hwmon.glob("fan*_input"):
                value=number(path)
                if value is not None:
                    label=_read(path.with_name(path.name.replace("_input","_label")),path.stem)
                    item.setdefault("fans",[]).append({"label":label,"rpm":value})
                    item.setdefault("fan_rpm",value)
            for filename,key,divisor in (("power1_average","power_w",1_000_000),
                                         ("power1_input","power_w",1_000_000)):
                value=number(hwmon/filename)
                if value is not None:
                    item[key]=round(value/divisor,1)
                    break
        for filename,key in (("mem_info_vram_used","vram_used_mb"),("mem_info_vram_total","vram_total_mb")):
            value=number(device/filename)
            if value is not None: item[key]=round(value/1024**2)
        for filename,key in (("pp_dpm_sclk","sclk_mhz"),("pp_dpm_mclk","mclk_mhz")):
            match=re.search(r"\*\s*([0-9]+)Mhz",_read(device/filename))
            if match: item[key]=int(match.group(1))
        if len(item)>2: result.append(item)
    return result

def _network():
    rows=[]
    for line in _read(PROC/"net/dev").splitlines()[2:]:
        if ":" not in line: continue
        name,raw=line.split(":",1); p=raw.split()
        try: rows.append({"interface":name.strip(),"rx_bytes":int(p[0]),"rx_packets":int(p[1]),
                          "tx_bytes":int(p[8]),"tx_packets":int(p[9])})
        except (ValueError,IndexError): pass
    return rows


def _disk_io():
    rows=[]
    for line in _read(PROC/"diskstats").splitlines():
        p=line.split()
        if len(p)<14 or p[2].startswith(("loop","ram","zram")): continue
        if (SYS / "class/block" / p[2] / "partition").exists(): continue
        try: rows.append({"device":p[2],"reads":int(p[3]),"read_sectors":int(p[5]),"read_ms":int(p[6]),
                          "writes":int(p[7]),"write_sectors":int(p[9]),"write_ms":int(p[10]),
                          "in_flight":int(p[11]),"io_ms":int(p[12])})
        except ValueError: pass
    return rows


def _sensors():
    rows = []
    for hwmon in (SYS / "class/hwmon").glob("hwmon*"):
        chip = _read(hwmon / "name", hwmon.name)
        try:
            device_path = str((hwmon / "device").resolve())
        except OSError:
            device_path = ""
        device_name = Path(device_path).name if device_path else ""
        for pattern, suffix, key, divisor in (
            ("temp*_input", "_input", "temperature_c", 1000),
            ("fan*_input", "_input", "fan_rpm", 1),
        ):
            for path in hwmon.glob(pattern):
                try:
                    value = int(_read(path)) / divisor
                except ValueError:
                    continue
                label = _read(path.with_name(path.name.replace(suffix, "_label")), path.stem)
                rows.append({
                    "chip": chip, "label": label, "sensor": path.name,
                    "device_name": device_name, "device_path": device_path,
                    key: round(value, 1),
                })
    return rows


def _attach_thermal_telemetry(cpu, disk_io, sensors):
    cpu_chips = ("coretemp", "k10temp", "zenpower", "cpu_thermal", "x86_pkg_temp")
    cpu_sensors = [
        item for item in sensors
        if "temperature_c" in item and any(token in item.get("chip", "").casefold() for token in cpu_chips)
    ]
    cpu["temperature_sensors"] = [
        {key: item[key] for key in ("chip", "label", "temperature_c")}
        for item in cpu_sensors
    ]
    if cpu_sensors:
        preferred = next(
            (item for item in cpu_sensors if item.get("label", "").casefold() in ("tdie", "package id 0", "cpu package")),
            None,
        )
        cpu["temperature_c"] = (preferred or max(cpu_sensors, key=lambda item: item["temperature_c"]))["temperature_c"]

    for disk in disk_io:
        try:
            block_path = (SYS / "class/block" / disk["device"] / "device").resolve()
        except OSError:
            block_path = None
        matched = []
        if block_path:
            for sensor in sensors:
                sensor_path = sensor.get("device_path")
                if not sensor_path or "temperature_c" not in sensor:
                    continue
                try:
                    target = Path(sensor_path)
                    related = target == block_path or target in block_path.parents or block_path in target.parents
                except (OSError, ValueError):
                    related = False
                if related and target != Path("/sys/devices"):
                    matched.append(sensor)
        disk["temperature_sensors"] = [
            {key: item[key] for key in ("chip", "label", "temperature_c")}
            for item in matched
        ]
        if matched:
            disk["temperature_c"] = max(item["temperature_c"] for item in matched)

def _user_services() -> list[dict[str, Any]]:
    """Return user systemd services with their live resource counters."""
    try:
        listed = subprocess.run(
            ["systemctl", "--user", "list-units", "--type=service", "--all", "--no-legend", "--plain", "--no-pager"],
            capture_output=True, text=True, timeout=3, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    units = []
    for line in listed.stdout.splitlines():
        fields = line.split(None, 4)
        if len(fields) >= 4:
            units.append({
                "unit": fields[0], "load": fields[1], "active": fields[2],
                "sub": fields[3], "description": fields[4] if len(fields) > 4 else "",
            })
    if not units:
        return []
    properties = {}
    try:
        shown = subprocess.run(
            ["systemctl", "--user", "show", *[item["unit"] for item in units],
             "--property=Id,MainPID,MemoryCurrent,CPUUsageNSec,TasksCurrent,ControlGroup"],
            capture_output=True, text=True, timeout=4, check=False,
        )
        current = {}
        for line in shown.stdout.splitlines() + [""]:
            if not line.strip():
                if current.get("Id"):
                    properties[current["Id"]] = current
                current = {}
            elif "=" in line:
                key, value = line.split("=", 1)
                if key == "Id" and current.get("Id"):
                    properties[current["Id"]] = current
                    current = {}
                current[key] = value
    except (OSError, subprocess.TimeoutExpired):
        pass
    rows = []
    for item in units:
        props = properties.get(item["unit"], {})
        def number(key):
            try:
                value = int(props.get(key, "0"))
                return value if value >= 0 else 0
            except ValueError:
                return 0
        rows.append({
            **item, "main_pid": number("MainPID"),
            "memory_bytes": number("MemoryCurrent"), "cpu_ns": number("CPUUsageNSec"),
            "tasks": number("TasksCurrent"), "control_group": props.get("ControlGroup", ""),
        })
    return rows


def collect_snapshot(
    include_processes: bool = True,
    include_services: bool = True,
) -> dict[str, Any]:
    try:
        load = tuple(os.getloadavg())
    except OSError:
        load = ()
    try:
        disk = shutil.disk_usage(Path.home())
    except OSError as error:
        raise ModuleError(f"Could not read home filesystem usage: {error}") from error
    try:
        uptime = float(_read(PROC / "uptime").split()[0])
    except (ValueError, IndexError):
        uptime = 0.0
    sensors = _sensors()
    cpu = _cpu()
    disk_io = _disk_io()
    _attach_thermal_telemetry(cpu, disk_io, sensors)
    return {
        "timestamp": time.time(),
        "hostname": os.uname().nodename,
        "kernel": os.uname().release,
        "uptime_seconds": uptime,
        "memory": _memory(),
        "cpu": cpu,
        "load_average": load,
        "disk": {"total": disk.total, "used": disk.used, "free": disk.free},
        "disk_io": disk_io,
        "network": _network(),
        "sensors": sensors,
        "gpu": _gpu(),
        "processes": _processes() if include_processes else [],
        "user_services": _user_services() if include_services else [],
    }


WIDGET_DEFAULTS = {
    "show_cpu": True,
    "show_gpu": True,
    "show_memory": True,
    "show_swap": True,
    "show_storage": True,
    "show_network": True,
    "show_cpu_temperature": True,
    "show_cpu_frequency": True,
    "show_gpu_edge": True,
    "show_gpu_hotspot": True,
    "show_disk_temperature": True,
    "show_cores": False,
    "show_vram": True,
    "show_gpu_clocks": True,
    "show_gpu_fans": True,
    "show_per_disk": True,
    "show_graphs": True,
    "density": "balanced",
    "layout": "stacked",
    "refresh_seconds": 2,
    "graph_height": 56,
    "background_opacity": 88,
}


def load_widget_config() -> dict[str, Any]:
    path = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "hyprdesk" / "monitor-widget.json"
    result = dict(WIDGET_DEFAULTS)
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return result
    if not isinstance(loaded, dict):
        return result
    for key, default in WIDGET_DEFAULTS.items():
        value = loaded.get(key, default)
        if isinstance(default, bool) and isinstance(value, bool):
            result[key] = value
        elif key == "density" and value in ("compact", "balanced", "detailed"):
            result[key] = value
        elif key == "layout" and value in ("stacked", "two-column"):
            result[key] = value
        elif key == "refresh_seconds" and isinstance(value, int) and not isinstance(value, bool):
            result[key] = max(1, min(10, value))
        elif key == "graph_height" and isinstance(value, int) and not isinstance(value, bool):
            result[key] = max(32, min(120, value))
        elif key == "background_opacity" and isinstance(value, int) and not isinstance(value, bool):
            result[key] = max(35, min(100, value))
    return result


def save_widget_config(values: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(values, dict):
        raise ModuleError("Widget settings must be an object.")
    result = dict(WIDGET_DEFAULTS)
    for key, value in values.items():
        if key not in WIDGET_DEFAULTS:
            raise ModuleError(f"Unknown widget setting: {key}")
        default = WIDGET_DEFAULTS[key]
        if isinstance(default, bool):
            if not isinstance(value, bool):
                raise ModuleError(f"{key} must be true or false.")
            result[key] = value
        elif key == "density":
            if value not in ("compact", "balanced", "detailed"):
                raise ModuleError("Widget density must be compact, balanced or detailed.")
            result[key] = value
        elif key == "layout":
            if value not in ("stacked", "two-column"):
                raise ModuleError("Widget layout must be stacked or two-column.")
            result[key] = value
        elif key == "refresh_seconds":
            if isinstance(value, bool) or not isinstance(value, int):
                raise ModuleError("Widget refresh interval must be an integer.")
            result[key] = max(1, min(10, value))
        elif key == "graph_height":
            if isinstance(value, bool) or not isinstance(value, int):
                raise ModuleError("Widget graph height must be an integer.")
            result[key] = max(32, min(120, value))
        elif key == "background_opacity":
            if isinstance(value, bool) or not isinstance(value, int):
                raise ModuleError("Widget background opacity must be an integer.")
            result[key] = max(35, min(100, value))
    path = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "hyprdesk" / "monitor-widget.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)
    return result



ALERT_DEFAULTS = {
    "enabled": True,
    "cpu_percent": 90,
    "memory_percent": 90,
    "gpu_hotspot_c": 90,
    "disk_temperature_c": 65,
    "cooldown_seconds": 60,
}


def load_alert_config() -> dict[str, Any]:
    path = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "hyprdesk" / "monitor-alerts.json"
    result = dict(ALERT_DEFAULTS)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return result
    if not isinstance(data, dict):
        return result
    if isinstance(data.get("enabled"), bool):
        result["enabled"] = data["enabled"]
    for key, default in ALERT_DEFAULTS.items():
        if key == "enabled":
            continue
        value = data.get(key, default)
        if isinstance(value, int) and not isinstance(value, bool):
            low, high = (5, 100) if key.endswith("percent") else (10, 120) if key.endswith("_c") else (10, 600)
            result[key] = max(low, min(high, value))
    return result


def save_alert_config(values: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(values, dict):
        raise ModuleError("Alert settings must be an object.")
    result = dict(ALERT_DEFAULTS)
    for key, value in values.items():
        if key not in ALERT_DEFAULTS:
            raise ModuleError(f"Unknown alert setting: {key}")
        if key == "enabled":
            if not isinstance(value, bool):
                raise ModuleError("Alerts enabled must be true or false.")
            result[key] = value
            continue
        if isinstance(value, bool) or not isinstance(value, int):
            raise ModuleError(f"{key} must be an integer.")
        low, high = (5, 100) if key.endswith("percent") else (10, 120) if key.endswith("_c") else (10, 600)
        result[key] = max(low, min(high, value))
    path = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "hyprdesk" / "monitor-alerts.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix="monitor-alerts.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return result


def terminate_process(pid: int) -> str:
    if isinstance(pid,bool) or not isinstance(pid,int) or pid<=1 or pid==os.getpid():
        raise ModuleError("Select a valid user process.")
    processes={item["pid"]:item for item in _processes()}
    if pid not in processes: raise ModuleError("The process is no longer running under your user account.")
    try:
        if os.stat(f"/proc/{pid}").st_uid!=os.getuid():
            raise ModuleError("HyprDesk can only end processes owned by your user.")
        os.kill(pid,signal.SIGTERM)
    except ProcessLookupError as error: raise ModuleError("The process has already exited.") from error
    except PermissionError as error: raise ModuleError("Permission denied; no elevated privileges are attempted.") from error
    except OSError as error: raise ModuleError(f"Could not end process: {error}") from error
    return f"Termination signal sent to {processes[pid]['command']} (PID {pid})."
