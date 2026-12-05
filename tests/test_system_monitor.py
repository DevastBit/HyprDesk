import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import system_monitor as monitor
from module_manager import ModuleError


class SystemMonitorTests(unittest.TestCase):
    def test_process_list_filters_to_current_user(self):
        class Result:
            returncode = 0
            stderr = ""
            stdout = "10 1000 12.5 3.2 firefox\n11 0 90 20 root-task\n"
        with patch.object(monitor.os, "getuid", return_value=1000), patch.object(
            monitor.subprocess, "run", return_value=Result()
        ):
            rows = monitor._processes()
        self.assertEqual([row["pid"] for row in rows], [10])
        self.assertEqual(rows[0]["command"], "firefox")

    def test_terminate_only_allows_listed_user_processes(self):
        with patch.object(monitor, "_processes", return_value=[{"pid": 123, "command":"editor"}]), patch.object(
            monitor.os, "getuid", return_value=1000
        ), patch.object(monitor.os, "stat") as stat, patch.object(monitor.os, "kill") as kill:
            stat.return_value.st_uid = 1000
            self.assertIn("PID 123", monitor.terminate_process(123))
            kill.assert_called_once_with(123, monitor.signal.SIGTERM)
        with patch.object(monitor, "_processes", return_value=[]):
            with self.assertRaises(ModuleError):
                monitor.terminate_process(123)


    def test_gpu_telemetry_reads_supported_sysfs_metrics(self):
        import tempfile
        root = Path(tempfile.mkdtemp())
        device = root / "card0" / "device"
        (device / "hwmon" / "hwmon0").mkdir(parents=True)
        (device / "gpu_busy_percent").write_text("37")
        (device / "hwmon" / "hwmon0" / "temp1_input").write_text("61500")
        (device / "hwmon" / "hwmon0" / "fan1_input").write_text("1200")
        (device / "hwmon" / "hwmon0" / "power1_average").write_text("85000000")
        (device / "mem_info_vram_used").write_text(str(2 * 1024**3))
        (device / "mem_info_vram_total").write_text(str(8 * 1024**3))
        result = monitor._gpu(root)
        self.assertEqual(result[0]["busy_percent"], 37)
        self.assertEqual(result[0]["temperature_c"], 61.5)
        self.assertEqual(result[0]["fan_rpm"], 1200)
        self.assertEqual(result[0]["power_w"], 85.0)
        self.assertEqual(result[0]["vram_used_mb"], 2048)
        self.assertEqual(result[0]["vram_total_mb"], 8192)

    def test_rejects_pid_one_and_self(self):
        with self.assertRaises(ModuleError):
            monitor.terminate_process(1)
        with self.assertRaises(ModuleError):
            monitor.terminate_process(os.getpid())


if __name__ == "__main__":
    unittest.main()
