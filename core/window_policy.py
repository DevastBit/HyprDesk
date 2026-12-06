from __future__ import annotations

import json
import os
import subprocess
import sys


def _hyprctl_json(*args: str):
    result = subprocess.run(
        ["hyprctl", "-j", *args],
        check=True,
        capture_output=True,
        text=True,
        timeout=2,
    )
    return json.loads(result.stdout)


def _dispatch_lua(expression: str) -> None:
    result = subprocess.run(
        ["hyprctl", "dispatch", expression],
        check=False,
        capture_output=True,
        text=True,
        timeout=2,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        if detail:
            print(f"HyprDesk: window placement: {detail}", file=sys.stderr)


def install_floating_policy(Gtk, GLib) -> None:
    """Float HyprDesk windows, then size and center the main control center."""
    watched: set[int] = set()
    configured: set[str] = set()

    def apply_policy(_window=None, _event=None):
        retry_state = {"count": 0}

        def apply_once():
            retry_state["count"] += 1
            needs_retry = False
            try:
                clients = _hyprctl_json("clients")
                monitors = _hyprctl_json("monitors")
                if not isinstance(clients, list) or not isinstance(monitors, list):
                    return False
                own_clients = [
                    client for client in clients
                    if isinstance(client, dict)
                    and client.get("pid") == os.getpid()
                    and client.get("address")
                ]
                if not own_clients:
                    needs_retry = True
                monitor_by_id = {
                    monitor.get("id"): monitor for monitor in monitors
                    if isinstance(monitor, dict)
                }
                for client in own_clients:
                    address = str(client["address"]).replace('"', "")
                    if not client.get("floating"):
                        _dispatch_lua(
                            "hl.dsp.window.float({ "
                            f'window = "address:{address}", action = "set" '
                            "})"
                        )
                        # Hyprland dispatch is asynchronous. Re-read client state
                        # before applying geometry; never assume float succeeded.
                        needs_retry = True
                        continue

                    title = str(client.get("title") or client.get("initialTitle") or "")
                    if title != "HyprDesk" or address in configured:
                        continue

                    monitor = monitor_by_id.get(client.get("monitor"))
                    if monitor is None and monitors:
                        monitor = next((item for item in monitors if isinstance(item, dict)), None)
                    if not monitor:
                        needs_retry = True
                        continue

                    scale = float(monitor.get("scale") or 1.0)
                    if scale <= 0:
                        scale = 1.0
                    monitor_width = int(float(monitor.get("width") or 0) / scale)
                    monitor_height = int(float(monitor.get("height") or 0) / scale)
                    if monitor_width < 1 or monitor_height < 1:
                        needs_retry = True
                        continue

                    width = max(1, int(monitor_height * 0.70))
                    height = max(1, round(width * 1.10))
                    x = int(monitor.get("x") or 0) + (monitor_width - width) // 2
                    y = int(monitor.get("y") or 0) + (monitor_height - height) // 2
                    _dispatch_lua(
                        "hl.dsp.window.resize({ "
                        f'window = "address:{address}", x = {width}, y = {height}, relative = false '
                        "})"
                    )
                    _dispatch_lua(
                        "hl.dsp.window.move({ "
                        f'window = "address:{address}", x = {x}, y = {y}, relative = false '
                        "})"
                    )
                    configured.add(address)

                if needs_retry and retry_state["count"] < 20:
                    GLib.timeout_add(120, apply_once)
                return False
            except (OSError, subprocess.SubprocessError, ValueError, TypeError) as error:
                print(f"HyprDesk: could not enforce floating window policy: {error}", file=sys.stderr)
                if retry_state["count"] < 20:
                    GLib.timeout_add(250, apply_once)
                return False

        GLib.timeout_add(80, apply_once)
        return False

    def discover_toplevels():
        for window in Gtk.Window.list_toplevels():
            identity = id(window)
            if identity in watched:
                continue
            watched.add(identity)
            window.set_decorated(False)
            window.connect("map-event", apply_policy)
            if window.get_mapped():
                apply_policy(window, None)
        return True

    GLib.timeout_add(200, discover_toplevels)
