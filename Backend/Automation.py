"""Operating-system and browser automation module for Windows desktop tasks."""

from __future__ import annotations

import ctypes
import os
import re
import subprocess
import webbrowser
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus

from Backend.Config import DATA_DIR

WEBSITE_SHORTCUTS: dict[str, str] = {
    "google": "https://www.google.com",
    "youtube": "https://www.youtube.com",
    "wikipedia": "https://www.wikipedia.org",
    "github": "https://github.com",
    "gmail": "https://mail.google.com",
    "spotify": "https://open.spotify.com",
    "stackoverflow": "https://stackoverflow.com",
    "stack overflow": "https://stackoverflow.com",
    "chatgpt": "https://chatgpt.com",
}

APP_EXECUTABLES: dict[str, tuple[str, str]] = {
    "notepad": ("notepad.exe", "notepad.exe"),
    "calculator": ("calc.exe", "CalculatorApp.exe"),
    "calc": ("calc.exe", "CalculatorApp.exe"),
    "paint": ("mspaint.exe", "mspaint.exe"),
    "cmd": ("cmd.exe", "cmd.exe"),
    "command prompt": ("cmd.exe", "cmd.exe"),
    "powershell": ("powershell.exe", "powershell.exe"),
    "explorer": ("explorer.exe", "explorer.exe"),
    "file explorer": ("explorer.exe", "explorer.exe"),
    "task manager": ("taskmgr.exe", "Taskmgr.exe"),
    "chrome": ("chrome", "chrome.exe"),
    "google chrome": ("chrome", "chrome.exe"),
    "edge": ("msedge", "msedge.exe"),
    "microsoft edge": ("msedge", "msedge.exe"),
    "vs code": ("code", "Code.exe"),
    "vscode": ("code", "Code.exe"),
}


def open_target(query: str) -> str:
    """Open a desktop application or website."""
    target = re.sub(r"^(open|launch|start)\s+", "", query.strip(), flags=re.IGNORECASE)
    target = re.sub(r"\s+in\s+browser$", "", target, flags=re.IGNORECASE).strip()
    lower = target.lower()

    if not target:
        return "Please specify an application or website to open."

    # 1. Known websites or explicit URLs
    if lower in WEBSITE_SHORTCUTS:
        url = WEBSITE_SHORTCUTS[lower]
        webbrowser.open(url)
        return f"Opening {target} in your default browser ({url})."

    if lower.startswith(("http://", "https://")) or re.match(r"^[a-z0-9-]+\.[a-z]{2,}", lower):
        url = target if lower.startswith(("http://", "https://")) else f"https://{target}"
        webbrowser.open(url)
        return f"Opening {url} in your browser."

    # 2. Known Windows applications
    if lower in APP_EXECUTABLES:
        cmd, _ = APP_EXECUTABLES[lower]
        try:
            subprocess.Popen(cmd, shell=True)
            return f"Launching {target}."
        except Exception as exc:
            return f"Could not launch {target}: {exc}"

    # 3. Attempt Windows start / search fallback
    try:
        os.startfile(target)  # type: ignore[attr-defined]
        return f"Opening {target}."
    except Exception:
        webbrowser.open(f"https://www.google.com/search?q={quote_plus(target)}")
        return f"I couldn't find '{target}' locally, so I searched for it in your browser."


def close_target(query: str) -> str:
    """Close a running Windows application by name."""
    target = re.sub(r"^(close|kill|terminate|exit)\s+", "", query.strip(), flags=re.IGNORECASE).strip()
    lower = target.lower()

    if not target:
        return "Please specify which application you want to close."

    proc_name = APP_EXECUTABLES.get(lower, (lower, f"{lower}.exe"))[1]
    try:
        import psutil

        closed = 0
        for proc in psutil.process_iter(["name"]):
            name = (proc.info.get("name") or "").lower()
            if name == proc_name.lower() or lower in name:
                proc.terminate()
                closed += 1
        if closed:
            return f"Closed {closed} process(es) matching '{target}'."
        return f"No running process found for '{target}'."
    except Exception as exc:
        return f"Unable to close '{target}': {exc}"


def play_media(query: str) -> str:
    """Play a requested song or video on YouTube."""
    topic = re.sub(r"^play\s+", "", query.strip(), flags=re.IGNORECASE)
    topic = re.sub(r"\s+on\s+youtube$", "", topic, flags=re.IGNORECASE).strip()
    if not topic:
        return "Please tell me what song or video you want to play."

    try:
        import pywhatkit

        pywhatkit.playonyt(topic)
        return f"Playing '{topic}' on YouTube."
    except Exception:
        url = f"https://www.youtube.com/results?search_query={quote_plus(topic)}"
        webbrowser.open(url)
        return f"Opened YouTube search for '{topic}'."


def _send_media_key(vk_code: int) -> None:
    """Send a Windows virtual key press (used for system volume control)."""
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    user32.keybd_event(vk_code, 0, 0, 0)
    user32.keybd_event(vk_code, 0, 2, 0)


def handle_system_command(query: str) -> str:
    """Handle screenshots, CPU/RAM/battery checks, and volume controls."""
    lower = query.lower()

    if "screenshot" in lower:
        try:
            from PIL import ImageGrab

            shots_dir = DATA_DIR / "Screenshots"
            shots_dir.mkdir(parents=True, exist_ok=True)
            filename = shots_dir / f"screenshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            img = ImageGrab.grab()
            img.save(filename)
            return f"Screenshot saved to {filename}."
        except Exception as exc:
            return f"Failed to capture screenshot: {exc}"

    if any(k in lower for k in ("cpu", "ram", "memory", "battery", "system info", "system status")):
        try:
            import psutil

            cpu = psutil.cpu_percent(interval=0.4)
            mem = psutil.virtual_memory()
            battery = psutil.sensors_battery()
            bat_str = (
                f"{battery.percent:.0f}% ({'charging' if battery.power_plugged else 'on battery'})"
                if battery
                else "N/A (desktop or no battery sensor)"
            )
            return (
                f"System Status — CPU: {cpu:.1f}%, "
                f"RAM: {mem.percent:.1f}% ({mem.used // (1024 ** 3)}/{mem.total // (1024 ** 3)} GB), "
                f"Battery: {bat_str}."
            )
        except Exception as exc:
            return f"Unable to read system telemetry: {exc}"

    if "mute" in lower:
        _send_media_key(0xAD)  # VK_VOLUME_MUTE
        return "Toggled system audio mute."
    if any(k in lower for k in ("increase volume", "volume up", "louder")):
        for _ in range(5):
            _send_media_key(0xAF)  # VK_VOLUME_UP
        return "Increased system volume."
    if any(k in lower for k in ("decrease volume", "volume down", "quieter", "lower volume")):
        for _ in range(5):
            _send_media_key(0xAE)  # VK_VOLUME_DOWN
        return "Decreased system volume."

    return "Supported system commands: take screenshot, system status (CPU/RAM/battery), volume up/down, and mute."
