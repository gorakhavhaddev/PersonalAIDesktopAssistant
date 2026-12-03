"""Central request orchestrator connecting NLU IntentClassifier to all assistant modules."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from Backend.Automation import close_target, handle_system_command, open_target, play_media
from Backend.Chatbot import ChatbotEngine
from Backend.Config import Config
from Backend.ImageGeneration import generate_image
from Backend.IntentClassifier import IntentClassifier
from Backend.RealtimeSearchEngine import (
    get_current_time_and_date,
    get_weather,
    search_web,
    search_wikipedia,
)
from Backend.SongRecommender import SongRecommender
from Backend.StateManager import (
    append_chat_message,
    log_reminder_request,
    set_response,
    set_status,
)


@dataclass
class AssistantResponse:
    intent: str
    confidence: float
    text: str
    image_path: Path | None = None
    should_exit: bool = False

    def to_dict(self) -> dict:
        return {
            "intent": self.intent,
            "confidence": round(self.confidence, 3),
            "response": self.text,
            "image_path": str(self.image_path) if self.image_path else None,
            "should_exit": self.should_exit,
        }


class AssistantCore:
    """Coordinates NLU classification, execution, state updates, and history logging."""

    def __init__(self) -> None:
        self.classifier = IntentClassifier()
        self.chatbot = ChatbotEngine()
        self.song_recommender = SongRecommender()

    def process_query(self, raw_query: str) -> AssistantResponse:
        """Process a user query end-to-end and return a structured AssistantResponse."""
        query = raw_query.strip()
        if not query:
            return AssistantResponse("general", 1.0, "Please enter or say a command.")

        set_status("Thinking...")
        clauses = self.classifier.split_and_classify(query)

        responses: list[str] = []
        primary_intent = clauses[0].intent
        primary_conf = clauses[0].confidence
        generated_image: Path | None = None
        should_exit = False

        for item in clauses:
            intent = item.intent
            q = item.query

            if intent == "time_date":
                responses.append(get_current_time_and_date())
            elif intent == "wikipedia":
                responses.append(search_wikipedia(q))
            elif intent == "weather":
                responses.append(get_weather(q))
            elif intent == "realtime":
                responses.append(search_web(q))
            elif intent == "song_recommend":
                responses.append(self.song_recommender.format_recommendation_response(q))
            elif intent == "image_generate":
                msg, img_path = generate_image(q)
                responses.append(msg)
                if img_path is not None:
                    generated_image = img_path
            elif intent == "open":
                responses.append(open_target(q))
            elif intent == "close":
                responses.append(close_target(q))
            elif intent == "play":
                responses.append(play_media(q))
            elif intent == "system":
                responses.append(handle_system_command(q))
            elif intent == "reminder":
                entry = log_reminder_request(q)
                responses.append(
                    f"Reminder intent recognized and saved to local log ({entry['created_at']}): "
                    f"\"{q}\". Note: Automated background reminder alarms/notifications are "
                    f"planned as a future enhancement."
                )
            elif intent == "exit":
                responses.append(f"Goodbye {Config.USER_NAME}! Closing {Config.ASSISTANT_NAME}.")
                should_exit = True
            else:
                responses.append(self.chatbot.reply(q))

        combined_text = "\n\n".join(responses)
        append_chat_message("user", query, intent=primary_intent)
        append_chat_message("assistant", combined_text, intent=primary_intent)
        set_response(f"{Config.ASSISTANT_NAME}: {combined_text}")
        set_status("Available...")

        return AssistantResponse(
            intent=primary_intent,
            confidence=primary_conf,
            text=combined_text,
            image_path=generated_image,
            should_exit=should_exit,
        )
