"""PyQt5 Desktop GUI for Personal AI Desktop Assistant."""

from __future__ import annotations

import html
import sys
import webbrowser
from pathlib import Path

from PyQt5.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtGui import QFont, QPixmap
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from Backend.AssistantCore import AssistantCore, AssistantResponse
from Backend.Config import Config
from Backend.SongRecommender import SongRecommender
from Backend.SpeechToText import WebVoiceBridgeServer, listen_microphone
from Backend.StateManager import (
    clear_chat_history,
    get_mic_status,
    get_response,
    get_status,
    initialize_runtime_files,
    load_chat_history,
    load_reminders,
)
from Backend.TextToSpeech import speak, stop_speaking


DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0b1120;
    color: #e2e8f0;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}
QFrame#Sidebar {
    background-color: #0f172a;
    border-right: 1px solid #1e293b;
}
QFrame#Card {
    background-color: #111c33;
    border: 1px solid #1e293b;
    border-radius: 12px;
}
QLabel#BrandTitle {
    font-size: 18px;
    font-weight: 700;
    color: #38bdf8;
}
QLabel#StatusBadge {
    background-color: #172554;
    color: #38bdf8;
    border: 1px solid #1d4ed8;
    border-radius: 12px;
    padding: 6px 12px;
    font-weight: 600;
}
QPushButton {
    background-color: #1e293b;
    color: #e2e8f0;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 8px 14px;
    font-weight: 600;
}
QPushButton:hover {
    border-color: #38bdf8;
    background-color: #24324a;
}
QPushButton#PrimaryBtn {
    background-color: #0284c7;
    border: 1px solid #38bdf8;
    color: #ffffff;
}
QPushButton#PrimaryBtn:hover {
    background-color: #0369a1;
}
QPushButton#MicBtn {
    background-color: #6d28d9;
    border: 1px solid #a855f7;
    color: #ffffff;
}
QPushButton#MicBtn:hover {
    background-color: #5b21b6;
}
QPushButton#NavBtn {
    text-align: left;
    padding: 10px 14px;
    border: none;
    background-color: transparent;
}
QPushButton#NavBtn:hover {
    background-color: #1e293b;
}
QLineEdit, QComboBox {
    background-color: #0f172a;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 9px 12px;
}
QLineEdit:focus {
    border-color: #38bdf8;
}
QTextBrowser {
    background-color: #0f172a;
    border: 1px solid #1e293b;
    border-radius: 12px;
    padding: 12px;
    color: #f1f5f9;
}
"""


class QueryWorker(QThread):
    finished_signal = pyqtSignal(object)

    def __init__(self, core: AssistantCore, query: str, speak_reply: bool, tts_engine: str) -> None:
        super().__init__()
        self.core = core
        self.query = query
        self.speak_reply = speak_reply
        self.tts_engine = tts_engine

    def run(self) -> None:
        response = self.core.process_query(self.query)
        self.finished_signal.emit(response)
        if self.speak_reply and response.text:
            speak(response.text, engine_override=self.tts_engine)


class MicWorker(QThread):
    transcript_signal = pyqtSignal(bool, str)

    def run(self) -> None:
        ok, text = listen_microphone()
        self.transcript_signal.emit(ok, text)


class AssistantMainWindow(QMainWindow):
    """Main PyQt5 desktop application window."""

    def __init__(self) -> None:
        super().__init__()
        initialize_runtime_files()
        self.core = AssistantCore()
        self.song_recommender = SongRecommender()
        self.workers: list[QThread] = []
        self._last_seen_history_count = 0

        self.web_bridge = WebVoiceBridgeServer(
            lambda q: self.core.process_query(q).to_dict()
        )
        self.web_bridge_url = self.web_bridge.start()

        self.setWindowTitle(f"Personal AI Desktop Assistant — {Config.ASSISTANT_NAME}")
        self.resize(1120, 720)
        self.setStyleSheet(DARK_STYLESHEET)

        self._build_ui()
        self._reload_chat_display()
        self._refresh_logs_view()

        # Periodic sync with local IPC files (Status.data, ChatLog.json)
        self.sync_timer = QTimer(self)
        self.sync_timer.timeout.connect(self._sync_local_state)
        self.sync_timer.start(600)

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QHBoxLayout(root)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Left Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(250)
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(16, 20, 16, 20)
        side_layout.setSpacing(10)

        brand = QLabel(f"{Config.ASSISTANT_NAME} AI")
        brand.setObjectName("BrandTitle")
        sub = QLabel("Personal Desktop Assistant")
        sub.setStyleSheet("color: #94a3b8; font-size: 12px;")

        self.status_badge = QLabel("Available...")
        self.status_badge.setObjectName("StatusBadge")
        self.status_badge.setAlignment(Qt.AlignCenter)

        side_layout.addWidget(brand)
        side_layout.addWidget(sub)
        side_layout.addSpacing(6)
        side_layout.addWidget(self.status_badge)
        side_layout.addSpacing(12)

        # Navigation Buttons
        for idx, label in enumerate(
            ["Assistant Chat", "Song Recommender", "Image Studio", "History & IPC Logs"]
        ):
            btn = QPushButton(label)
            btn.setObjectName("NavBtn")
            btn.clicked.connect(lambda _, i=idx: self._switch_page(i))
            side_layout.addWidget(btn)

        side_layout.addSpacing(14)
        quick_lbl = QLabel("Quick Actions")
        quick_lbl.setStyleSheet("color: #94a3b8; font-weight: 600; font-size: 12px;")
        side_layout.addWidget(quick_lbl)

        for label, cmd in [
            ("Current Time & Date", "What time is it?"),
            ("System Status", "Check system status"),
            ("Weather Update", "What is the weather today?"),
            ("Tell a Joke", "Tell me a joke"),
        ]:
            qbtn = QPushButton(label)
            qbtn.clicked.connect(lambda _, c=cmd: self._submit_query(c))
            side_layout.addWidget(qbtn)

        web_btn = QPushButton("Open Web Voice UI (HTML/JS)")
        web_btn.setObjectName("PrimaryBtn")
        web_btn.clicked.connect(self._open_web_voice)
        side_layout.addWidget(web_btn)

        side_layout.addStretch()

        # TTS Controls
        self.tts_checkbox = QCheckBox("Enable Voice Output (TTS)")
        self.tts_checkbox.setChecked(True)
        side_layout.addWidget(self.tts_checkbox)

        self.tts_combo = QComboBox()
        self.tts_combo.addItems(["pyttsx3 (Offline)", "gtts (Google TTS)"])
        if Config.TTS_ENGINE == "gtts":
            self.tts_combo.setCurrentIndex(1)
        side_layout.addWidget(self.tts_combo)

        stop_tts_btn = QPushButton("Stop Speaking")
        stop_tts_btn.clicked.connect(stop_speaking)
        side_layout.addWidget(stop_tts_btn)

        main_layout.addWidget(sidebar)

        # Right Stacked Workspace
        self.pages = QStackedWidget()
        main_layout.addWidget(self.pages, stretch=1)

        self.pages.addWidget(self._build_chat_page())
        self.pages.addWidget(self._build_song_page())
        self.pages.addWidget(self._build_image_page())
        self.pages.addWidget(self._build_logs_page())

    def _build_chat_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("Conversational Workspace")
        title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        self.intent_label = QLabel("Intent: ready")
        self.intent_label.setStyleSheet("color: #38bdf8; font-weight: 600;")
        clear_btn = QPushButton("Clear Chat")
        clear_btn.clicked.connect(self._clear_chat)
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.intent_label)
        header.addWidget(clear_btn)
        layout.addLayout(header)

        self.chat_browser = QTextBrowser()
        self.chat_browser.setOpenExternalLinks(True)
        layout.addWidget(self.chat_browser, stretch=1)

        input_row = QHBoxLayout()
        self.query_input = QLineEdit()
        self.query_input.setPlaceholderText(
            "Type a question or command (e.g., 'who is Alan Turing', 'recommend workout songs', 'open notepad')..."
        )
        self.query_input.returnPressed.connect(self._on_send_clicked)

        self.mic_btn = QPushButton("Speak (Mic)")
        self.mic_btn.setObjectName("MicBtn")
        self.mic_btn.clicked.connect(self._on_mic_clicked)

        send_btn = QPushButton("Send")
        send_btn.setObjectName("PrimaryBtn")
        send_btn.clicked.connect(self._on_send_clicked)

        input_row.addWidget(self.query_input, stretch=1)
        input_row.addWidget(self.mic_btn)
        input_row.addWidget(send_btn)
        layout.addLayout(input_row)

        return page

    def _build_song_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("Chatbot Song Recommender System")
        title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        layout.addWidget(title)

        controls = QHBoxLayout()
        self.mood_input = QLineEdit()
        self.mood_input.setPlaceholderText("Describe your mood, activity, or genre (e.g., 'calm study instrumental', 'happy hindi')...")
        self.mood_input.returnPressed.connect(self._run_song_recommender)

        rec_btn = QPushButton("Recommend Songs")
        rec_btn.setObjectName("PrimaryBtn")
        rec_btn.clicked.connect(self._run_song_recommender)
        controls.addWidget(self.mood_input, stretch=1)
        controls.addWidget(rec_btn)
        layout.addLayout(controls)

        mood_row = QHBoxLayout()
        for mood in ("Happy", "Calm / Relax", "Study / Focus", "Workout", "Sad", "Hindi Romantic"):
            btn = QPushButton(mood)
            btn.clicked.connect(lambda _, m=mood: self._quick_recommend(m))
            mood_row.addWidget(btn)
        layout.addLayout(mood_row)

        self.song_browser = QTextBrowser()
        self.song_browser.setOpenExternalLinks(True)
        layout.addWidget(self.song_browser, stretch=1)
        self._quick_recommend("Study / Focus")
        return page

    def _build_image_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("AI Image Studio")
        title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        layout.addWidget(title)

        row = QHBoxLayout()
        self.image_prompt_input = QLineEdit()
        self.image_prompt_input.setPlaceholderText("Enter an image prompt (e.g., 'futuristic cyberpunk city at night')...")
        self.image_prompt_input.returnPressed.connect(self._run_image_generation)
        gen_btn = QPushButton("Generate Image")
        gen_btn.setObjectName("PrimaryBtn")
        gen_btn.clicked.connect(self._run_image_generation)
        row.addWidget(self.image_prompt_input, stretch=1)
        row.addWidget(gen_btn)
        layout.addLayout(row)

        self.image_status_label = QLabel("Generated images are saved in Data/GeneratedImages/.")
        self.image_status_label.setStyleSheet("color: #94a3b8;")
        layout.addWidget(self.image_status_label)

        self.image_preview = QLabel("No image generated in this session yet.")
        self.image_preview.setAlignment(Qt.AlignCenter)
        self.image_preview.setMinimumHeight(420)
        self.image_preview.setStyleSheet(
            "background-color: #0f172a; border: 1px dashed #334155; border-radius: 12px; color: #64748b;"
        )
        layout.addWidget(self.image_preview, stretch=1)
        return page

    def _build_logs_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        top = QHBoxLayout()
        title = QLabel("Local IPC Files, Reminders & ChatLog.json")
        title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self._refresh_logs_view)
        top.addWidget(title)
        top.addStretch()
        top.addWidget(refresh_btn)
        layout.addLayout(top)

        self.logs_browser = QTextBrowser()
        layout.addWidget(self.logs_browser, stretch=1)
        return page

    def _switch_page(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        if index == 3:
            self._refresh_logs_view()

    def _selected_tts_engine(self) -> str:
        return "gtts" if self.tts_combo.currentIndex() == 1 else "pyttsx3"

    def _on_send_clicked(self) -> None:
        text = self.query_input.text().strip()
        if not text:
            return
        self.query_input.clear()
        self._submit_query(text)

    def _submit_query(self, text: str) -> None:
        self.pages.setCurrentIndex(0)
        self.status_badge.setText("Thinking...")
        worker = QueryWorker(
            self.core,
            text,
            speak_reply=self.tts_checkbox.isChecked(),
            tts_engine=self._selected_tts_engine(),
        )
        worker.finished_signal.connect(self._on_query_finished)
        worker.finished.connect(lambda: self._cleanup_worker(worker))
        self.workers.append(worker)
        worker.start()

    def _on_query_finished(self, response: AssistantResponse) -> None:
        self.intent_label.setText(f"Intent: {response.intent} ({response.confidence:.0%})")
        self._reload_chat_display()
        self._refresh_logs_view()
        if response.image_path and Path(response.image_path).exists():
            self._display_image(Path(response.image_path), response.text)
        if response.should_exit:
            QTimer.singleShot(1200, self.close)

    def _on_mic_clicked(self) -> None:
        self.mic_btn.setEnabled(False)
        self.mic_btn.setText("Listening...")
        worker = MicWorker()
        worker.transcript_signal.connect(self._on_mic_result)
        worker.finished.connect(lambda: self._cleanup_worker(worker))
        self.workers.append(worker)
        worker.start()

    def _on_mic_result(self, ok: bool, text: str) -> None:
        self.mic_btn.setEnabled(True)
        self.mic_btn.setText("Speak (Mic)")
        if ok and text:
            self._submit_query(text)
        else:
            self._append_system_notice(text)

    def _append_system_notice(self, message: str) -> None:
        safe = html.escape(message)
        self.chat_browser.append(
            f'<div style="color:#fbbf24; margin:6px 0;"><b>[Notice]</b> {safe}</div>'
        )

    def _reload_chat_display(self) -> None:
        history = load_chat_history()
        self._last_seen_history_count = len(history)
        blocks: list[str] = []
        if not history:
            blocks.append(
                f'<div style="color:#94a3b8; padding:10px;">'
                f'Welcome! Ask {html.escape(Config.ASSISTANT_NAME)} anything, use the microphone, '
                f'or open the HTML/CSS/JS Web Voice Companion at <code>{html.escape(self.web_bridge_url)}</code>.'
                f"</div>"
            )
        for item in history:
            role = item.get("role", "assistant")
            content = html.escape(item.get("content", "")).replace("\n", "<br>")
            intent = html.escape(item.get("intent", ""))
            ts = html.escape(item.get("timestamp", ""))
            if role == "user":
                blocks.append(
                    f'<div style="background:#164e63; padding:10px 14px; border-radius:10px; margin:6px 0;">'
                    f'<div style="font-size:11px; color:#7dd3fc;"><b>{html.escape(Config.USER_NAME)}</b> &bull; {ts}</div>'
                    f"<div>{content}</div></div>"
                )
            else:
                blocks.append(
                    f'<div style="background:#1e293b; padding:10px 14px; border-radius:10px; margin:6px 0;">'
                    f'<div style="font-size:11px; color:#c084fc;"><b>{html.escape(Config.ASSISTANT_NAME)}</b> [{intent}] &bull; {ts}</div>'
                    f"<div>{content}</div></div>"
                )
        self.chat_browser.setHtml("".join(blocks))
        sb = self.chat_browser.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _clear_chat(self) -> None:
        clear_chat_history()
        self._reload_chat_display()
        self._refresh_logs_view()

    def _quick_recommend(self, mood: str) -> None:
        self.mood_input.setText(mood)
        self._run_song_recommender()

    def _run_song_recommender(self) -> None:
        query = self.mood_input.text().strip() or "recommend songs"
        songs = self.song_recommender.recommend(query, limit=5)
        html_cards = ["<h3>Recommended Tracks</h3>"]
        for idx, s in enumerate(songs, start=1):
            html_cards.append(
                f'<div style="background:#1e293b; padding:12px; border-radius:10px; margin:8px 0;">'
                f'<b>{idx}. {html.escape(s.title)}</b> — {html.escape(s.artist)}<br>'
                f'<span style="color:#38bdf8;">{html.escape(s.genre)} | {html.escape(s.language)}</span><br>'
                f'<span style="color:#cbd5e1;">{html.escape(s.reason)}</span><br>'
                f'<a style="color:#38bdf8;" href="{html.escape(s.youtube_url)}">Open on YouTube</a>'
                f"</div>"
            )
        self.song_browser.setHtml("".join(html_cards))

    def _run_image_generation(self) -> None:
        prompt = self.image_prompt_input.text().strip()
        if not prompt:
            return
        self._submit_query(f"generate image of {prompt}")
        self.pages.setCurrentIndex(2)

    def _display_image(self, image_path: Path, status_text: str) -> None:
        pixmap = QPixmap(str(image_path))
        if not pixmap.isNull():
            scaled = pixmap.scaled(680, 420, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            self.image_preview.setPixmap(scaled)
        self.image_status_label.setText(status_text)

    def _open_web_voice(self) -> None:
        url = self.web_bridge.start()
        webbrowser.open(url)
        self._append_system_notice(f"Opened Web Voice Companion in browser: {url}")

    def _refresh_logs_view(self) -> None:
        reminders = load_reminders()
        history = load_chat_history()
        lines = [
            f"<b>Status.data:</b> {html.escape(get_status())}",
            f"<b>Mic.data:</b> {get_mic_status()}",
            f"<b>Responses.data:</b> {html.escape(get_response()[:200])}",
            f"<b>Web Voice Bridge URL:</b> {html.escape(self.web_bridge_url)}",
            f"<b>ChatLog.json entries:</b> {len(history)}",
            f"<b>Reminders.json entries:</b> {len(reminders)}",
            "<hr><b>Recent Reminder Intent Logs:</b>",
        ]
        if reminders:
            for rem in reminders[-10:]:
                lines.append(
                    f"• [{html.escape(rem.get('created_at', ''))}] {html.escape(rem.get('text', ''))} "
                    f"({html.escape(rem.get('status', ''))})"
                )
        else:
            lines.append("No reminder intents logged yet.")
        self.logs_browser.setHtml("<br>".join(lines))

    def _sync_local_state(self) -> None:
        self.status_badge.setText(get_status())
        current_history = load_chat_history()
        if len(current_history) != self._last_seen_history_count:
            self._reload_chat_display()

    def _cleanup_worker(self, worker: QThread) -> None:
        if worker in self.workers:
            self.workers.remove(worker)

    def closeEvent(self, event) -> None:  # noqa: N802
        stop_speaking()
        self.web_bridge.stop()
        super().closeEvent(event)


def launch_gui() -> int:
    """Create QApplication and launch the PyQt5 main window."""
    app = QApplication(sys.argv)
    window = AssistantMainWindow()
    window.show()
    return app.exec_()
