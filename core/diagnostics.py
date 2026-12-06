from __future__ import annotations

import json
from datetime import datetime, timezone

from module_manager import ModuleError
from window_workspace import _hyprctl, list_monitors, list_windows, list_workspaces


def collect_diagnostics() -> str:
    """Build an on-demand, read-only Hyprland diagnostic report."""
    sections: list[str] = [
        "HyprDesk System Diagnostics",
        f"Generated: {datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')}",
        "",
    ]

    for title, command in (("Hyprland version", ("version",)), ("Configuration errors", ("configerrors",))):
        sections.extend((title, "-" * len(title)))
        try:
            output = _hyprctl(*command).strip()
            sections.append(output or "No output returned.")
        except ModuleError as error:
            sections.append(f"Unavailable: {error}")
        sections.append("")

    for title, getter, formatter in (
        ("Displays", list_monitors, lambda rows: [
            f"{row['name']}: {row['width']}x{row['height']} @ {row['refresh_rate']:.2f} Hz, "
            f"scale {row['scale']:g}, position {row['x']},{row['y']}"
            for row in rows
        ]),
        ("Open windows", list_windows, lambda rows: [
            f"{row['title']} [{row['class']}] — workspace {row['workspace_name']}, monitor {row['monitor']}"
            for row in rows
        ]),
        ("Workspaces", list_workspaces, lambda rows: [
            f"{row['name']} — monitor {row['monitor']}, {row['windows']} window(s)"
            for row in rows
        ]),
    ):
        sections.extend((title, "-" * len(title)))
        try:
            lines = formatter(getter())
            sections.extend(lines or ["None reported."])
        except ModuleError as error:
            sections.append(f"Unavailable: {error}")
        sections.append("")

    return "\n".join(sections).rstrip() + "\n"
