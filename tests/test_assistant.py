"""Automated tests for Personal AI Desktop Assistant core modules."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from Backend.AIMLEngine import AIMLEngine
from Backend.AssistantCore import AssistantCore
from Backend.IntentClassifier import IntentClassifier
from Backend.SongRecommender import SongRecommender
from Backend.StateManager import (
    append_chat_message,
    clear_chat_history,
    get_status,
    initialize_runtime_files,
    load_chat_history,
    set_status,
)


class TestAssistantModules(unittest.TestCase):
    def setUp(self) -> None:
        initialize_runtime_files()

    def test_aiml_patterns_and_srai(self) -> None:
        aiml = AIMLEngine()
        greeting = aiml.respond("hello")
        self.assertIsNotNone(greeting)
        self.assertTrue(len(greeting) > 0)

        alias = aiml.respond("hi")
        self.assertIsNotNone(alias)

        name_set = aiml.respond("my name is Gorakh")
        self.assertIn("gorakh", name_set.lower())
        name_get = aiml.respond("what is my name")
        self.assertIn("gorakh", name_get.lower())

    def test_intent_classifier_routing(self) -> None:
        clf = IntentClassifier()
        cases = {
            "what time is it": "time_date",
            "search wikipedia for python": "wikipedia",
            "recommend me a calm study song": "song_recommend",
            "generate image of a mountain": "image_generate",
            "open notepad": "open",
            "close notepad": "close",
            "play believer on youtube": "play",
            "check cpu usage and battery": "system",
            "remind me to submit report": "reminder",
            "exit assistant": "exit",
        }
        for query, expected in cases.items():
            result = clf.classify(query)
            self.assertEqual(result.intent, expected, f"Failed for query: {query}")

    def test_song_recommender(self) -> None:
        rec = SongRecommender()
        songs = rec.recommend("calm study instrumental", limit=3)
        self.assertEqual(len(songs), 3)
        formatted = rec.format_recommendation_response("recommend hindi romantic songs")
        self.assertIn("https://www.youtube.com/results?search_query=", formatted)

    def test_state_manager_ipc_and_chatlog(self) -> None:
        set_status("Testing...")
        self.assertEqual(get_status(), "Testing...")
        set_status("Available...")

        clear_chat_history()
        append_chat_message("user", "hello", intent="general")
        history = load_chat_history()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["content"], "hello")
        clear_chat_history()

    def test_assistant_core_offline_flows(self) -> None:
        core = AssistantCore()

        res_time = core.process_query("what time is it")
        self.assertEqual(res_time.intent, "time_date")
        self.assertIn("It is", res_time.text)

        res_song = core.process_query("recommend workout songs")
        self.assertEqual(res_song.intent, "song_recommend")
        self.assertIn("recommendations", res_song.text.lower())

        res_rem = core.process_query("remind me to drink water")
        self.assertEqual(res_rem.intent, "reminder")
        self.assertIn("Reminder intent recognized", res_rem.text)

        res_img = core.process_query("generate image of sunrise over mountains")
        self.assertEqual(res_img.intent, "image_generate")
        self.assertIsNotNone(res_img.image_path)
        self.assertTrue(Path(res_img.image_path).exists())

        res_exit = core.process_query("exit")
        self.assertTrue(res_exit.should_exit)

        clear_chat_history()

    def test_web_voice_bridge_http_api(self) -> None:
        import urllib.request
        from Backend.SpeechToText import WebVoiceBridgeServer

        core = AssistantCore()
        bridge = WebVoiceBridgeServer(lambda q: core.process_query(q).to_dict())
        bridge.port = 18765
        url = bridge.start()
        try:
            with urllib.request.urlopen(url, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                html_text = resp.read().decode("utf-8")
                self.assertIn("Voice Companion", html_text)

            req = urllib.request.Request(
                "http://127.0.0.1:18765/api/query",
                data=json.dumps({"query": "what time is it"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(payload["intent"], "time_date")
                self.assertIn("It is", payload["response"])
        finally:
            bridge.stop()
            clear_chat_history()

    def test_pyqt5_gui_initialization(self) -> None:
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt5.QtWidgets import QApplication
        from Frontend.GUI import AssistantMainWindow

        app = QApplication.instance() or QApplication([])
        window = AssistantMainWindow()
        self.assertIn("Personal AI Desktop Assistant", window.windowTitle())
        window.close()


if __name__ == "__main__":
    unittest.main()
