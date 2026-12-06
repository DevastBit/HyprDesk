from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from module_manager import ModuleError


def _run(args: list[str], *, input_text: str | None = None, timeout: int = 15) -> subprocess.CompletedProcess:
    try:
        result = subprocess.run(
            args, input=input_text, text=True, capture_output=True,
            check=False, timeout=timeout,
        )
    except FileNotFoundError as error:
        raise ModuleError(f"Missing dependency: {args[0]}") from error
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ModuleError(f"Desktop utility failed: {error}") from error
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip() or "unknown error"
        raise ModuleError(detail)
    return result


def clipboard_read() -> str:
    if not shutil.which("wl-paste"):
        raise ModuleError("wl-paste is not installed. Install wl-clipboard.")
    result = _run(["wl-paste", "--no-newline"], timeout=5)
    if len(result.stdout.encode("utf-8")) > 1_000_000:
        raise ModuleError("Clipboard text is larger than 1 MB; it is not loaded into the editor.")
    return result.stdout


def clipboard_copy(value: str) -> None:
    if not isinstance(value, str):
        raise ModuleError("Clipboard content must be text.")
    if len(value.encode("utf-8")) > 1_000_000:
        raise ModuleError("Clipboard text is limited to 1 MB.")
    if not shutil.which("wl-copy"):
        raise ModuleError("wl-copy is not installed. Install wl-clipboard.")
    _run(["wl-copy"], input_text=value, timeout=5)


def clipboard_clear() -> None:
    if not shutil.which("wl-copy"):
        raise ModuleError("wl-copy is not installed. Install wl-clipboard.")
    _run(["wl-copy", "--clear"], timeout=5)


def screenshot_directory() -> Path:
    pictures = os.environ.get("XDG_PICTURES_DIR")
    directory = Path(pictures).expanduser() if pictures else Path.home() / "Pictures"
    return directory / "Screenshots"


def _timestamp_filename() -> str:
    return datetime.now().strftime("hyprdesk-%Y%m%d-%H%M%S.png")


def take_screenshot(region: bool = False) -> Path:
    if not shutil.which("grim"):
        raise ModuleError("grim is not installed. Install grim to capture screenshots.")
    directory = screenshot_directory()
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise ModuleError(f"Cannot create screenshot directory: {error}") from error
    filename = _timestamp_filename()
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    target = directory / filename
    counter = 1
    while True:
        try:
            descriptor = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(descriptor)
            break
        except FileExistsError:
            target = directory / f"{stem}-{counter}{suffix}"
            counter += 1
        except OSError as error:
            raise ModuleError(f"Cannot reserve screenshot file: {error}") from error

    try:
        args = ["grim"]
        if region:
            if not shutil.which("slurp"):
                raise ModuleError("slurp is not installed. Install slurp for region screenshots.")
            selection = _run(["slurp", "-f", "%x,%y %wx%h"], timeout=60).stdout.strip()
            if not selection:
                raise ModuleError("Screenshot selection was cancelled.")
            args.extend(["-g", selection])
        args.append(str(target))
        _run(args, timeout=30)
        if not target.is_file() or target.stat().st_size == 0:
            raise ModuleError("Screenshot command did not produce an image.")
        return target
    except ModuleError:
        target.unlink(missing_ok=True)
        raise
