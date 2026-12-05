import json
import os
import sys
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
from window_policy import install_floating_policy  # noqa: E402


class FakeHeaderBar:
    def __init__(self):
        self.close_button = False
        self.title = ""
    def set_show_close_button(self, value):
        self.close_button = value
    def set_title(self, value):
        self.title = value


class FakeWindow:
    def __init__(self):
        self.handlers = {}
        self.titlebar = None
    def connect(self, signal, callback):
        self.handlers[signal] = callback
    def get_mapped(self):
        return True
    def get_titlebar(self):
        return self.titlebar
    def get_title(self):
        return "HyprDesk dialog"
    def set_titlebar(self, titlebar):
        self.titlebar = titlebar


class FakeGtkWindow:
    windows = []
    @classmethod
    def list_toplevels(cls):
        return cls.windows


class FakeGtk:
    Window = FakeGtkWindow
    HeaderBar = FakeHeaderBar


class FakeGLib:
    callbacks = []
    @classmethod
    def timeout_add(cls, interval, callback):
        cls.callbacks.append((interval, callback))
        return len(cls.callbacks)


class FloatingPolicyTests(unittest.TestCase):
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
        run.side_effect = [
            CompletedProcess([], 0, stdout=json.dumps(clients), stderr=""),
            CompletedProcess([], 0, stdout="", stderr=""),
            CompletedProcess([], 0, stdout="", stderr=""),
        ]

        install_floating_policy(FakeGtk, FakeGLib)
        discover = FakeGLib.callbacks[0][1]
        self.assertTrue(discover())
        self.assertTrue(FakeGtkWindow.windows[0].titlebar.close_button)
        self.assertEqual(FakeGtkWindow.windows[0].titlebar.title, "HyprDesk dialog")
        apply_once = FakeGLib.callbacks[-1][1]
        self.assertFalse(apply_once())

        dispatches = [call.args[0] for call in run.call_args_list[1:]]
        self.assertEqual(len(dispatches), 2)
        self.assertIn('window = "address:0xabc"', dispatches[0][2])
        self.assertIn('window = "address:0xdef"', dispatches[1][2])
        self.assertTrue(all('action = "set"' in args[2] for args in dispatches))

    @patch("window_policy.subprocess.run")
    def test_already_floating_windows_are_not_dispatched(self, run):
        clients = [{"pid": os.getpid(), "address": "0xabc", "floating": True}]
        run.return_value = CompletedProcess([], 0, stdout=json.dumps(clients), stderr="")
        install_floating_policy(FakeGtk, FakeGLib)
        FakeGLib.callbacks[0][1]()
        self.assertFalse(FakeGLib.callbacks[-1][1]())
        self.assertEqual(run.call_count, 1)


if __name__ == "__main__":
    unittest.main()
