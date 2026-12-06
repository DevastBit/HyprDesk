from __future__ import annotations

import json
import os
import subprocess
import sys
import threading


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
    """Float HyprDesk windows without running Hyprland IPC on GTK's UI thread."""
    watched: set[int] = set()
    configured: set[str] = set()
    pending: set[int] = set()

    def apply_policy(_window=None, _event=None):
        identity = id(_window) if _window is not None else 0
        if identity in pending:
            return False
        pending.add(identity)

        def worker():
            retry = False
            try:
                clients = _hyprctl_json("clients")
                monitors = _hyprctl_json("monitors")
                if not isinstance(clients, list) or not isinstance(monitors, list):
                    return
                own_clients = [
                    client for client in clients
                    if isinstance(client, dict)
                    and client.get("pid") == os.getpid()
                    and client.get("address")
                ]
                if not own_clients:
                    retry = True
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
                        retry = True
                        continue
                    title = str(client.get("title") or client.get("initialTitle") or "")
                    if title != "HyprDesk" or address in configured:
                        continue
                    monitor = monitor_by_id.get(client.get("monitor"))
                    if monitor is None and monitors:
                        monitor = next((item for item in monitors if isinstance(item, dict)), None)
                    if not monitor:
                        retry = True
                        continue
                    scale = float(monitor.get("scale") or 1.0)
                    if scale <= 0:
                        scale = 1.0
                    monitor_width = int(float(monitor.get("width") or 0) / scale)
                    monitor_height = int(float(monitor.get("height") or 0) / scale)
                    if monitor_width < 1 or monitor_height < 1:
                        retry = True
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
            except (OSError, subprocess.SubprocessError, ValueError, TypeError) as error:
                print(f"HyprDesk: could not enforce floating window policy: {error}", file=sys.stderr)
                retry = True
            finally:
                def finish():
                    pending.discard(identity)
                    if retry:
                        GLib.timeout_add(250, apply_policy)
                    return False
                GLib.idle_add(finish)

        threading.Thread(target=worker, name="hyprdesk-window-policy", daemon=True).start()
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
