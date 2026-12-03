"""Thread-safe local state and JSON conversation history manager."""

from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from Backend.Config import Config, DATA_DIR, FRONTEND_FILES_DIR

_LOCK = threading.RLock()

STATUS_FILE = FRONTEND_FILES_DIR / "Status.data"
MIC_FILE = FRONTEND_FILES_DIR / "Mic.data"
RESPONSES_FILE = FRONTEND_FILES_DIR / "Responses.data"
IMAGE_GEN_FILE = FRONTEND_FILES_DIR / "ImageGeneration.data"
CHATLOG_FILE = DATA_DIR / "ChatLog.json"
REMINDERS_FILE = DATA_DIR / "Reminders.json"


def _write_text(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")


def _read_text(path: Path, default: str = "") -> str:
    if not path.exists():
        return default
    return path.read_text(encoding="utf-8").strip()


def initialize_runtime_files() -> None:
    """Initialize required local IPC files and JSON stores if missing."""
    Config.ensure_directories()
    with _LOCK:
        if not STATUS_FILE.exists():
            _write_text(STATUS_FILE, "Available...")
        if not MIC_FILE.exists():
            _write_text(MIC_FILE, "False")
        if not RESPONSES_FILE.exists():
            _write_text(
                RESPONSES_FILE,
                f"{Config.ASSISTANT_NAME}: Hello {Config.USER_NAME}, I am ready to help.",
            )
        if not IMAGE_GEN_FILE.exists():
            _write_text(IMAGE_GEN_FILE, "False,")
        if not CHATLOG_FILE.exists():
            _write_text(CHATLOG_FILE, "[]")
        if not REMINDERS_FILE.exists():
            _write_text(REMINDERS_FILE, "[]")


def set_status(status: str) -> None:
    """Update the assistant status displayed in the GUI and web UI."""
    with _LOCK:
        _write_text(STATUS_FILE, status)


def get_status() -> str:
    """Read the current assistant status."""
    with _LOCK:
        return _read_text(STATUS_FILE, "Available...")


def set_mic_status(enabled: bool) -> None:
    """Update the microphone active flag."""
    with _LOCK:
        _write_text(MIC_FILE, "True" if enabled else "False")


def get_mic_status() -> bool:
    """Return True if the microphone is marked active."""
    with _LOCK:
        return _read_text(MIC_FILE, "False").lower() == "true"


def set_response(text: str) -> None:
    """Write the latest response text to Responses.data."""
    with _LOCK:
        _write_text(RESPONSES_FILE, text)


def get_response() -> str:
    """Read the latest response text from Responses.data."""
    with _LOCK:
        return _read_text(RESPONSES_FILE, "")


def set_image_generation_flag(prompt: str, active: bool = True) -> None:
    """Write image generation status flag."""
    with _LOCK:
        _write_text(IMAGE_GEN_FILE, f"{'True' if active else 'False'},{prompt}")


def load_chat_history() -> list[dict[str, Any]]:
    """Load conversation history from Data/ChatLog.json."""
    with _LOCK:
        if not CHATLOG_FILE.exists():
            return []
        try:
            data = json.loads(CHATLOG_FILE.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            return []


def append_chat_message(role: str, content: str, intent: str = "general") -> None:
    """Append a message entry to Data/ChatLog.json."""
    with _LOCK:
        history = load_chat_history()
        history.append(
            {
                "role": role,
                "content": content,
                "intent": intent,
                "timestamp": datetime.now().isoformat(timespec="seconds"),
            }
        )
        # Keep recent 200 turns to keep the log fast and readable
        history = history[-200:]
        _write_text(CHATLOG_FILE, json.dumps(history, indent=2, ensure_ascii=False))


def clear_chat_history() -> None:
    """Reset Data/ChatLog.json to an empty list."""
    with _LOCK:
        _write_text(CHATLOG_FILE, "[]")


def load_reminders() -> list[dict[str, Any]]:
    """Load locally logged reminder requests."""
    with _LOCK:
        if not REMINDERS_FILE.exists():
            return []
        try:
            data = json.loads(REMINDERS_FILE.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            return []


def log_reminder_request(raw_text: str) -> dict[str, Any]:
    """Record a classified reminder request in Data/Reminders.json."""
    with _LOCK:
        reminders = load_reminders()
        entry = {
            "text": raw_text,
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "status": "classified_logged",
        }
        reminders.append(entry)
        _write_text(REMINDERS_FILE, json.dumps(reminders, indent=2, ensure_ascii=False))
        return entry
