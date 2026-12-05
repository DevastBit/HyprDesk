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
            stdout = "10 1000 12.5 3.2 firefox\\n11 0 90 20 root-task\\n"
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

    def test_rejects_pid_one_and_self(self):
        with self.assertRaises(ModuleError):
            monitor.terminate_process(1)
        with self.assertRaises(ModuleError):
            monitor.terminate_process(os.getpid())


if __name__ == "__main__":
    unittest.main()
