"""Tools that act on the computer itself."""

from __future__ import annotations

import datetime
import platform
import re
import subprocess

from .registry import tool

APP_ALIASES_WINDOWS = {
    "calculator": "calc", "notepad": "notepad", "paint": "mspaint",
    "file explorer": "explorer", "explorer": "explorer", "files": "explorer",
    "command prompt": "cmd", "terminal": "wt", "settings": "ms-settings:",
    "vs code": "code", "vscode": "code", "visual studio code": "code",
    "word": "winword", "excel": "excel", "powerpoint": "powerpnt",
    "chrome": "chrome", "edge": "msedge", "spotify": "spotify:",
    "task manager": "taskmgr", "camera": "microsoft.windows.camera:",
}


@tool("Get the current date and time.")
def get_time() -> str:
    return datetime.datetime.now().strftime("It is %I:%M %p on %A, %d %B %Y.")


@tool("Report CPU, memory and battery status.")
def system_status() -> str:
    import psutil

    parts = [
        f"CPU at {psutil.cpu_percent(interval=0.5):.0f} percent",
        f"memory at {psutil.virtual_memory().percent:.0f} percent",
    ]
    battery = psutil.sensors_battery()
    if battery:
        state = "charging" if battery.power_plugged else "on battery"
        parts.append(f"battery at {battery.percent:.0f} percent, {state}")
    return ", ".join(parts) + "."


@tool(
    "Open an application on this computer.",
    {"name": {"type": "string", "description": "e.g. notepad, calculator, chrome, spotify"}},
    ["name"],
)
def open_app(name: str = "") -> str:
    clean = re.sub(r"[^A-Za-z0-9 ._-]", "", str(name)).strip()
    if not clean:
        return "No app name given."
    system = platform.system()
    if system == "Windows":
        target = APP_ALIASES_WINDOWS.get(clean.lower(), clean)
        subprocess.Popen(f'start "" "{target}"', shell=True)
    elif system == "Darwin":
        subprocess.Popen(["open", "-a", clean])
    else:
        subprocess.Popen([clean.lower().replace(" ", "-")])
    return f"Launching {clean}."


@tool("Lock the computer screen.")
def lock_computer() -> str:
    system = platform.system()
    if system == "Windows":
        subprocess.Popen(["rundll32.exe", "user32.dll,LockWorkStation"])
    elif system == "Darwin":
        subprocess.Popen(["pmset", "displaysleepnow"])
    else:
        subprocess.Popen(["loginctl", "lock-session"])
    return "Locking the computer."
