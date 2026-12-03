"""Speech-to-Text module & HTML/CSS/JS Web Voice Companion local bridge."""

from __future__ import annotations

import json
import threading
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

from Backend.Config import Config, WEB_VOICE_DIR
from Backend.StateManager import get_status, load_chat_history, set_mic_status, set_status


def listen_microphone(timeout: int = 5, phrase_time_limit: int = 8) -> tuple[bool, str]:
    """Listen via system microphone using SpeechRecognition + Google Speech API."""
    try:
        import speech_recognition as sr
    except ImportError:
        return False, "SpeechRecognition package is not installed."

    recognizer = sr.Recognizer()
    set_mic_status(True)
    set_status("Listening...")
    try:
        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.4)
            audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
        set_status("Recognizing...")
        transcript = recognizer.recognize_google(audio)
        return True, transcript.strip()
    except sr.WaitTimeoutError:
        return False, "No speech detected before timeout."
    except sr.UnknownValueError:
        return False, "Could not understand audio clearly. Please try again."
    except sr.RequestError as exc:
        return False, f"Google Speech Recognition API unavailable: {exc}"
    except Exception as exc:
        return False, (
            f"Microphone unavailable ({exc}). You can use the Browser Voice UI "
            f"(HTML/JS Web Speech API) or type directly."
        )
    finally:
        set_mic_status(False)
        set_status("Available...")


class WebVoiceBridgeServer:
    """Serves Frontend/WebVoice (HTML/CSS/JS) and handles /api/query requests from the browser."""

    def __init__(self, query_handler: Callable[[str], dict]) -> None:
        self.query_handler = query_handler
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.port = Config.WEB_VOICE_PORT

    def start(self) -> str:
        """Start the local HTTP bridge in a daemon thread and return its URL."""
        if self._server is not None:
            return f"http://127.0.0.1:{self.port}/Voice.html"

        handler_query = self.query_handler
        web_root = str(WEB_VOICE_DIR)

        class VoiceHTTPHandler(SimpleHTTPRequestHandler):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, directory=web_root, **kwargs)

            def log_message(self, format: str, *args) -> None:
                return

            def _send_json(self, payload: dict, status_code: int = 200) -> None:
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status_code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:
                if self.path == "/api/status":
                    self._send_json(
                        {
                            "assistant": Config.ASSISTANT_NAME,
                            "status": get_status(),
                            "history": load_chat_history()[-20:],
                        }
                    )
                    return
                if self.path in ("/", ""):
                    self.path = "/Voice.html"
                super().do_GET()

            def do_POST(self) -> None:
                if self.path != "/api/query":
                    self._send_json({"error": "Not found"}, status_code=404)
                    return
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                try:
                    data = json.loads(raw.decode("utf-8"))
                except json.JSONDecodeError:
                    self._send_json({"error": "Invalid JSON"}, status_code=400)
                    return

                query = str(data.get("query", "")).strip()
                if not query:
                    self._send_json({"error": "Empty query"}, status_code=400)
                    return

                result = handler_query(query)
                self._send_json(result)

        self._server = ThreadingHTTPServer(("127.0.0.1", self.port), VoiceHTTPHandler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return f"http://127.0.0.1:{self.port}/Voice.html"

    def open_in_browser(self, use_selenium: bool = False) -> str:
        """Open the HTML/CSS/JS Web Voice Companion in Chrome/Edge."""
        url = self.start()
        if use_selenium:
            try:
                from selenium import webdriver
                from selenium.webdriver.chrome.options import Options
                from selenium.webdriver.chrome.service import Service
                from webdriver_manager.chrome import ChromeDriverManager

                options = Options()
                options.add_argument("--use-fake-ui-for-media-stream")
                options.add_experimental_option("detach", True)
                service = Service(ChromeDriverManager().install())
                driver = webdriver.Chrome(service=service, options=options)
                driver.get(url)
                return url
            except Exception:
                pass

        webbrowser.open(url)
        return url

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
