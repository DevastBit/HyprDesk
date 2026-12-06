import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import system_monitor as monitor
from module_manager import ModuleError


class SystemMonitorTests(unittest.TestCase):
    def _fake_process(self, root, pid, uid, comm, utime=20, stime=5, rss=100):
        entry = root / str(pid)
        entry.mkdir()
        (entry / "status").write_text(f"Name:\t{comm}\nUid:\t{uid}\t{uid}\t{uid}\t{uid}\n")
        tail = ["S"] + ["0"] * 21
        tail[11], tail[12], tail[19], tail[21] = str(utime), str(stime), "100", str(rss)
        (entry / "stat").write_text(f"{pid} ({comm}) " + " ".join(tail))
        (entry / "comm").write_text(comm)
        (entry / "cmdline").write_bytes(f"/usr/bin/{comm}".encode() + b"\x00--test")
        (entry / "io").write_text("read_bytes: 4096\nwrite_bytes: 8192\n")
        (entry / "fd").mkdir()
        (entry / "fd" / "0").touch()
        return entry

    def test_process_inventory_filters_uid_and_resolves_desktop_icon(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._fake_process(root, 101, 1000, "browser")
            self._fake_process(root, 102, 0, "root-task")
            app = {"name": "Example Browser", "icon": "example-browser",
                   "desktop_file": "/usr/share/applications/example-browser.desktop"}
            with patch.object(monitor, "PROC", root), patch.object(monitor.os, "getuid", return_value=1000), patch.object(
                monitor, "_desktop_apps", return_value={"browser": app}
            ):
                rows = monitor._processes()
            self.assertEqual([row["pid"] for row in rows], [101])
            self.assertEqual(rows[0]["name"], "Example Browser")
            self.assertEqual(rows[0]["icon"], "example-browser")
            self.assertEqual(rows[0]["memory_bytes"], 100 * os.sysconf("SC_PAGE_SIZE"))
            self.assertEqual(rows[0]["read_bytes"], 4096)
            self.assertEqual(rows[0]["fd_count"], 1)

    def test_terminate_only_allows_listed_user_processes(self):
        with patch.object(monitor, "_processes", return_value=[{"pid": 123, "command": "editor"}]), patch.object(
            monitor.os, "getuid", return_value=1000
        ), patch.object(monitor.os, "stat") as stat, patch.object(monitor.os, "kill") as kill:
            stat.return_value.st_uid = 1000
            self.assertIn("PID 123", monitor.terminate_process(123))
            kill.assert_called_once_with(123, monitor.signal.SIGTERM)
        with patch.object(monitor, "_processes", return_value=[]):
            with self.assertRaises(ModuleError):
                monitor.terminate_process(123)

    def test_gpu_telemetry_reads_supported_sysfs_metrics(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            device = root / "card0" / "device"
            (device / "hwmon" / "hwmon0").mkdir(parents=True)
            (device / "gpu_busy_percent").write_text("37")
            (device / "hwmon" / "hwmon0" / "temp1_input").write_text("61500")
            (device / "hwmon" / "hwmon0" / "temp1_label").write_text("edge")
            (device / "hwmon" / "hwmon0" / "temp2_input").write_text("92500")
            (device / "hwmon" / "hwmon0" / "temp2_label").write_text("junction")
            (device / "hwmon" / "hwmon0" / "temp3_input").write_text("88000")
            (device / "hwmon" / "hwmon0" / "temp3_label").write_text("mem")
            (device / "hwmon" / "hwmon0" / "fan1_input").write_text("1200")
            (device / "hwmon" / "hwmon0" / "power1_average").write_text("85000000")
            (device / "mem_info_vram_used").write_text(str(2 * 1024**3))
            (device / "mem_info_vram_total").write_text(str(8 * 1024**3))
            result = monitor._gpu(root)
        self.assertEqual(result[0]["busy_percent"], 37)
        self.assertEqual(result[0]["temperature_c"], 61.5)
        self.assertEqual(result[0]["hotspot_c"], 92.5)
        self.assertEqual(result[0]["memory_temperature_c"], 88.0)
        self.assertEqual(len(result[0]["thermal_sensors"]), 3)
        self.assertEqual(result[0]["fan_rpm"], 1200)
        self.assertEqual(result[0]["fans"][0]["rpm"], 1200)
        self.assertEqual(result[0]["power_w"], 85.0)
        self.assertEqual(result[0]["vram_used_mb"], 2048)
        self.assertEqual(result[0]["vram_total_mb"], 8192)

    def test_cpu_parser_exposes_raw_counters_and_model(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "stat").write_text("cpu 100 0 50 850 0 0 0 0\ncpu0 100 0 50 850 0 0 0 0\n")
            (root / "cpuinfo").write_text("model name : Test CPU\n")
            with patch.object(monitor, "PROC", root), patch.object(monitor, "SYS", root):
                result = monitor._cpu()
        self.assertEqual(result["total_ticks"], 1000)
        self.assertEqual(result["idle_ticks"], 850)
        self.assertEqual(result["model"], "Test CPU")
        self.assertEqual(result["logical_cores"], os.cpu_count() or 0)

    def test_cpu_and_disk_thermal_sensors_are_attached_without_estimation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            block_device = root / "class" / "block" / "sda" / "device"
            block_device.mkdir(parents=True)
            hwmon = root / "class" / "hwmon" / "hwmon0"
            hwmon.mkdir(parents=True)
            (hwmon / "name").write_text("drivetemp")
            (hwmon / "device").symlink_to(block_device)
            (hwmon / "temp1_input").write_text("42000")
            (hwmon / "temp1_label").write_text("Drive Temperature")
            with patch.object(monitor, "SYS", root):
                sensors = monitor._sensors()
                cpu = {"temperature_sensors": []}
                disks = [{"device": "sda"}]
                monitor._attach_thermal_telemetry(cpu, disks, sensors)
        self.assertNotIn("temperature_c", cpu)
        self.assertEqual(disks[0]["temperature_c"], 42.0)
        self.assertEqual(disks[0]["temperature_sensors"][0]["chip"], "drivetemp")

    def test_disk_io_excludes_partitions_to_avoid_duplicate_device_totals(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "class" / "block" / "sda1").mkdir(parents=True)
            (root / "class" / "block" / "sda1" / "partition").write_text("1")
            diskstats = (
                "8 0 sda 10 0 20 0 30 0 40 0 0 50 0 0 0 0 0 0 0\n"
                "8 1 sda1 5 0 10 0 15 0 20 0 0 25 0 0 0 0 0 0 0\n"
            )
            (root / "diskstats").write_text(diskstats)
            with patch.object(monitor, "PROC", root), patch.object(monitor, "SYS", root):
                rows = monitor._disk_io()
        self.assertEqual([row["device"] for row in rows], ["sda"])

    def test_cpu_package_temperature_prefers_tdie_sensor(self):
        cpu = {}
        sensors = [
            {"chip": "k10temp", "label": "Tctl", "temperature_c": 61.0},
            {"chip": "k10temp", "label": "Tdie", "temperature_c": 54.5},
        ]
        monitor._attach_thermal_telemetry(cpu, [], sensors)
        self.assertEqual(cpu["temperature_c"], 54.5)
        self.assertEqual(len(cpu["temperature_sensors"]), 2)

    def test_widget_config_is_validated_and_persisted(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, {"XDG_CONFIG_HOME": directory}
        ):
            saved = monitor.save_widget_config({
                "show_cpu": False,
                "density": "detailed",
                "layout": "two-column",
                "refresh_seconds": 99,
                "graph_height": 20,
                "background_opacity": 10,
            })
            loaded = monitor.load_widget_config()
            self.assertFalse(loaded["show_cpu"])
            self.assertEqual(loaded["density"], "detailed")
            self.assertEqual(loaded["layout"], "two-column")
            self.assertEqual(loaded["refresh_seconds"], 10)
            self.assertEqual(loaded["graph_height"], 32)
            self.assertEqual(loaded["background_opacity"], 35)
            self.assertTrue((Path(directory) / "hyprdesk" / "monitor-widget.json").is_file())
            with self.assertRaises(ModuleError):
                monitor.save_widget_config({"unknown": True})

    def test_user_service_inventory_includes_live_resource_counters(self):
        listed = "demo.service loaded active running Demo service\nother.service loaded inactive dead Other service\n"
        shown = ("Id=demo.service\nMainPID=4321\nMemoryCurrent=1048576\nCPUUsageNSec=250000000\nTasksCurrent=3\nControlGroup=/user.slice/demo.service\n"
                 "Id=other.service\nMainPID=0\nMemoryCurrent=0\nCPUUsageNSec=0\nTasksCurrent=0\nControlGroup=/user.slice/other.service\n")
        with patch.object(monitor.subprocess, "run", side_effect=[
            monitor.subprocess.CompletedProcess([], 0, listed, ""),
            monitor.subprocess.CompletedProcess([], 0, shown, ""),
        ]) as run:
            rows = monitor._user_services()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["unit"], "demo.service")
        self.assertEqual(rows[0]["main_pid"], 4321)
        self.assertEqual(rows[0]["memory_bytes"], 1048576)
        self.assertEqual(rows[0]["cpu_ns"], 250000000)
        self.assertEqual(rows[0]["tasks"], 3)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(rows[1]["unit"], "other.service")
        self.assertEqual(rows[1]["active"], "inactive")

    def test_alert_config_is_clamped_and_persisted(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, {"XDG_CONFIG_HOME": directory}
        ):
            saved = monitor.save_alert_config({
                "enabled": False,
                "cpu_percent": 120,
                "memory_percent": 1,
                "gpu_hotspot_c": 150,
                "disk_temperature_c": 2,
                "cooldown_seconds": 999,
            })
            self.assertFalse(saved["enabled"])
            self.assertEqual(saved["cpu_percent"], 100)
            self.assertEqual(saved["memory_percent"], 5)
            self.assertEqual(saved["gpu_hotspot_c"], 120)
            self.assertEqual(saved["disk_temperature_c"], 10)
            self.assertEqual(saved["cooldown_seconds"], 600)
            self.assertEqual(monitor.load_alert_config(), saved)
            self.assertTrue((Path(directory) / "hyprdesk" / "monitor-alerts.json").is_file())
            with self.assertRaises(ModuleError):
                monitor.save_alert_config({"unknown": 1})

    def test_rejects_pid_one_and_self(self):
        with self.assertRaises(ModuleError):
            monitor.terminate_process(1)
        with self.assertRaises(ModuleError):
            monitor.terminate_process(os.getpid())


if __name__ == "__main__":
    unittest.main()
