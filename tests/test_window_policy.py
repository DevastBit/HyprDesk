import json
import os
import sys
import time
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
from window_policy import install_floating_policy  # noqa: E402


class FakeWindow:
    def __init__(self):
        self.handlers = {}
        self.decorated = True
    def set_decorated(self, value):
        self.decorated = value
    def connect(self, signal, callback):
        self.handlers[signal] = callback
    def get_mapped(self):
        return True


class FakeGtkWindow:
    windows = []
    @classmethod
    def list_toplevels(cls):
        return cls.windows


class FakeGtk:
    Window = FakeGtkWindow


class FakeGLib:
    callbacks = []
    @classmethod
    def timeout_add(cls, interval, callback):
        cls.callbacks.append((interval, callback))
        return len(cls.callbacks)

    @classmethod
    def idle_add(cls, callback):
        return callback()


class FloatingPolicyTests(unittest.TestCase):
    def wait_for_calls(self, mock, expected, timeout=2.0):
        deadline = time.monotonic() + timeout
        while mock.call_count < expected and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertGreaterEqual(mock.call_count, expected)

    def setUp(self):
        FakeGtkWindow.windows = [FakeWindow()]
        FakeGLib.callbacks = []

    @patch("window_policy.subprocess.run")
    def test_floats_every_client_owned_by_hyprdesk_process(self, run):
        clients = [
            {"pid": os.getpid(), "address": "0xabc", "floating": False},
            {"pid": os.getpid(), "address": "0xdef", "floating": False},
            {"pid": os.getpid() + 1, "address": "0x123", "floating": False},
        ]
        monitors = [{"id": 0, "width": 1920, "height": 1080, "scale": 1.0, "x": 0, "y": 0}]
        run.side_effect = [
            CompletedProcess([], 0, stdout=json.dumps(clients), stderr=""),
            CompletedProcess([], 0, stdout=json.dumps(monitors), stderr=""),
            CompletedProcess([], 0, stdout="", stderr=""),
            CompletedProcess([], 0, stdout="", stderr=""),
        ]

        install_floating_policy(FakeGtk, FakeGLib)
        discover = FakeGLib.callbacks[0][1]
        self.assertTrue(discover())
        self.assertFalse(FakeGtkWindow.windows[0].decorated)
        FakeGtkWindow.windows[0].handlers["map-event"]()
        self.wait_for_calls(run, 4)

        dispatches = [call.args[0] for call in run.call_args_list[2:]]
        self.assertEqual(len(dispatches), 2)
        self.assertIn('window = "address:0xabc"', dispatches[0][2])
        self.assertIn('window = "address:0xdef"', dispatches[1][2])
        self.assertTrue(all('action = "set"' in args[2] for args in dispatches))

    @patch("window_policy.subprocess.run")
    def test_already_floating_windows_are_not_dispatched(self, run):
        clients = [{"pid": os.getpid(), "address": "0xabc", "floating": True}]
        monitors = [{"id": 0, "width": 1920, "height": 1080, "scale": 1.0, "x": 0, "y": 0}]
        run.side_effect = [
            CompletedProcess([], 0, stdout=json.dumps(clients), stderr=""),
            CompletedProcess([], 0, stdout=json.dumps(monitors), stderr=""),
        ]
        install_floating_policy(FakeGtk, FakeGLib)
        FakeGLib.callbacks[0][1]()
        FakeGtkWindow.windows[0].handlers["map-event"]()
        self.wait_for_calls(run, 2)
        self.assertEqual(run.call_count, 2)

    @patch("window_policy.subprocess.run")
    def test_main_window_gets_exact_monitor_relative_size_and_center(self, run):
        clients = [{
            "pid": os.getpid(), "address": "0xabc", "floating": True,
            "title": "HyprDesk", "monitor": 0,
        }]
        monitors = [{
            "id": 0, "width": 1920, "height": 1080, "scale": 1.0,
            "x": 0, "y": 0,
        }]
        run.side_effect = [
            CompletedProcess([], 0, stdout=json.dumps(clients), stderr=""),
            CompletedProcess([], 0, stdout=json.dumps(monitors), stderr=""),
            CompletedProcess([], 0, stdout="", stderr=""),
            CompletedProcess([], 0, stdout="", stderr=""),
        ]
        install_floating_policy(FakeGtk, FakeGLib)
        FakeGLib.callbacks[0][1]()
        FakeGtkWindow.windows[0].handlers["map-event"]()
        self.wait_for_calls(run, 4)
        resize = run.call_args_list[2].args[0][2]
        move = run.call_args_list[3].args[0][2]
        self.assertIn("x = 756, y = 832", resize)
        self.assertIn("x = 582, y = 124", move)
        self.assertIn("relative = false", resize)
        self.assertIn("relative = false", move)


if __name__ == "__main__":
    unittest.main()
