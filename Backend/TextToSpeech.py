"""Dual-mode Text-to-Speech module supporting offline pyttsx3 and online gTTS."""

from __future__ import annotations

import os
import tempfile
import threading
from pathlib import Path

from Backend.Config import Config

_SPEECH_LOCK = threading.Lock()
_STOP_EVENT = threading.Event()


def _speak_with_pyttsx3(text: str) -> None:
    import pyttsx3

    engine = pyttsx3.init()
    engine.setProperty("rate", Config.TTS_RATE)
    voices = engine.getProperty("voices")
    if voices:
        # Prefer a clear natural voice if multiple are installed
        engine.setProperty("voice", voices[0].id)
    engine.say(text)
    engine.runAndWait()
    engine.stop()


def _speak_with_gtts(text: str) -> None:
    from gtts import gTTS
    import pygame

    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
        tmp_path = Path(tmp.name)

    try:
        tts = gTTS(text=text, lang="en", slow=False)
        tts.save(str(tmp_path))

        if not pygame.mixer.get_init():
            pygame.mixer.init()
        pygame.mixer.music.load(str(tmp_path))
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            if _STOP_EVENT.is_set():
                pygame.mixer.music.stop()
                break
            pygame.time.Clock().tick(10)
        pygame.mixer.music.unload()
    finally:
        if tmp_path.exists():
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def speak(text: str, engine_override: str | None = None) -> None:
    """Speak text aloud using the configured TTS engine, falling back safely."""
    cleaned = " ".join(text.split()).strip()
    if not cleaned:
        return

    # Keep spoken output concise if a response includes long URLs or multi-line search results
    spoken_lines = [
        line for line in text.splitlines() if not line.strip().startswith(("Source:", "Listen:"))
    ]
    spoken_text = " ".join(spoken_lines).strip()
    if len(spoken_text) > 450:
        spoken_text = spoken_text[:450].rsplit(" ", 1)[0] + ". Check the screen for full details."

    _STOP_EVENT.clear()
    preferred = (engine_override or Config.TTS_ENGINE).lower()

    with _SPEECH_LOCK:
        if preferred == "gtts":
            try:
                _speak_with_gtts(spoken_text)
                return
            except Exception:
                pass
        try:
            _speak_with_pyttsx3(spoken_text)
        except Exception:
            # Never crash the assistant if no audio output device is available
            pass


def stop_speaking() -> None:
    """Signal active TTS playback to stop."""
    _STOP_EVENT.set()
    try:
        import pygame

        if pygame.mixer.get_init() and pygame.mixer.music.get_busy():
            pygame.mixer.music.stop()
    except Exception:
        pass
