from __future__ import annotations

import json
import os
import subprocess
import sys


def install_floating_policy(Gtk, GLib) -> None:
    """Keep every HyprDesk toplevel (including dialogs) floating in Hyprland."""
    watched: set[int] = set()

    def apply_policy(_window=None, _event=None):
        attempts = 0

        def apply_once():
            nonlocal attempts
            attempts += 1
            try:
                result = subprocess.run(
                    ["hyprctl", "-j", "clients"],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=2,
                )
                clients = json.loads(result.stdout)
                own_clients = [
                    client for client in clients
                    if client.get("pid") == os.getpid() and client.get("address")
                ]
                if own_clients:
                    pending = False
                    for client in own_clients:
                        if client.get("floating"):
                            continue
                        address = str(client["address"]).replace('"', "")
                        dispatcher = (
                            "hl.dsp.window.float({ "
                            f'window = "address:{address}", action = "set" '
                            "})"
                        )
                        applied = subprocess.run(
                            ["hyprctl", "dispatch", dispatcher],
                            check=False,
                            capture_output=True,
                            text=True,
                            timeout=2,
                        )
                        if applied.returncode != 0:
                            pending = True
                            detail = (applied.stderr or applied.stdout).strip()
                            if detail:
                                print(f"HyprDesk: floating policy: {detail}", file=sys.stderr)
                    if not pending:
                        return False
            except (OSError, subprocess.SubprocessError, ValueError) as error:
                if attempts >= 20:
                    print(f"HyprDesk: could not enforce floating windows: {error}", file=sys.stderr)
                    return False

            return attempts < 20

        GLib.timeout_add(80, apply_once)
        return False

    def discover_toplevels():
        for window in Gtk.Window.list_toplevels():
            identity = id(window)
            if identity in watched:
                continue
            watched.add(identity)
            if window.get_titlebar() is None:
                headerbar = Gtk.HeaderBar()
                headerbar.set_show_close_button(True)
                title = window.get_title()
                if title:
                    headerbar.set_title(title)
                window.set_titlebar(headerbar)
            window.connect("map-event", apply_policy)
            if window.get_mapped():
                apply_policy(window, None)
        return True

    # Poll only the GTK toplevel registry; Hyprland is queried after a window maps.
    GLib.timeout_add(200, discover_toplevels)
