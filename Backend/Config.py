"""Centralized configuration and directory paths for Personal AI Desktop Assistant."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "Data"
AIML_DIR = DATA_DIR / "aiml"
GENERATED_IMAGES_DIR = DATA_DIR / "GeneratedImages"

FRONTEND_DIR = BASE_DIR / "Frontend"
FRONTEND_FILES_DIR = FRONTEND_DIR / "Files"
GRAPHICS_DIR = FRONTEND_DIR / "Graphics"
WEB_VOICE_DIR = FRONTEND_DIR / "WebVoice"

# Load .env if present
load_dotenv(BASE_DIR / ".env")


class Config:
    """Application settings loaded from environment variables with sensible defaults."""

    ASSISTANT_NAME: str = os.getenv("ASSISTANT_NAME", "Nova").strip() or "Nova"
    USER_NAME: str = os.getenv("USER_NAME", "User").strip() or "User"

    TTS_ENGINE: str = os.getenv("TTS_ENGINE", "pyttsx3").strip().lower()
    TTS_RATE: int = int(os.getenv("TTS_RATE", "175"))
    STT_ENGINE: str = os.getenv("STT_ENGINE", "auto").strip().lower()
    WEB_VOICE_PORT: int = int(os.getenv("WEB_VOICE_PORT", "8765"))

    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()

    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "").strip()
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()

    HUGGINGFACE_API_KEY: str = os.getenv("HUGGINGFACE_API_KEY", "").strip()
    HUGGINGFACE_IMAGE_MODEL: str = os.getenv(
        "HUGGINGFACE_IMAGE_MODEL", "black-forest-labs/FLUX.1-schnell"
    ).strip()

    WEATHER_API_KEY: str = os.getenv("WEATHER_API_KEY", "").strip()
    DEFAULT_CITY: str = os.getenv("DEFAULT_CITY", "Mumbai").strip() or "Mumbai"

    @classmethod
    def ensure_directories(cls) -> None:
        """Create required runtime directories if they do not already exist."""
        for directory in (
            DATA_DIR,
            AIML_DIR,
            GENERATED_IMAGES_DIR,
            FRONTEND_FILES_DIR,
            GRAPHICS_DIR,
            WEB_VOICE_DIR,
        ):
            directory.mkdir(parents=True, exist_ok=True)
