"""Natural Language Understanding (NLU) Intent Classifier & Router.

Combines deterministic command rules with a scikit-learn TF-IDF + LogisticRegression
classifier so both explicit commands ("open chrome", "generate image of sunset") and
natural conversational variations ("can you suggest some chill music?") route accurately.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline


@dataclass
class ClassifiedIntent:
    intent: str
    query: str
    confidence: float


# Curated training corpus covering all assistant modules
_TRAINING_SAMPLES: list[tuple[str, str]] = [
    # time_date
    ("what time is it", "time_date"),
    ("tell me the current time", "time_date"),
    ("what is today's date", "time_date"),
    ("what day is it today", "time_date"),
    ("current time and date", "time_date"),
    # wikipedia
    ("wikipedia python programming", "wikipedia"),
    ("search wikipedia for albert einstein", "wikipedia"),
    ("who is nikola tesla", "wikipedia"),
    ("what is artificial intelligence", "wikipedia"),
    ("explain quantum computing", "wikipedia"),
    ("tell me about machine learning", "wikipedia"),
    # weather
    ("what is the weather today", "weather"),
    ("weather forecast in mumbai", "weather"),
    ("is it raining outside", "weather"),
    ("temperature in delhi right now", "weather"),
    # song_recommend
    ("recommend me a song", "song_recommend"),
    ("suggest some happy music", "song_recommend"),
    ("i feel sad play something soothing", "song_recommend"),
    ("workout playlist song recommendation", "song_recommend"),
    ("recommend hindi romantic songs", "song_recommend"),
    ("i need study lo-fi music recommendations", "song_recommend"),
    ("suggest upbeat party songs", "song_recommend"),
    # image_generate
    ("generate image of a futuristic city", "image_generate"),
    ("create an image of an astronaut riding a horse", "image_generate"),
    ("draw a serene mountain landscape", "image_generate"),
    ("make a cyberpunk wallpaper", "image_generate"),
    # open
    ("open notepad", "open"),
    ("launch calculator", "open"),
    ("open youtube", "open"),
    ("open google chrome", "open"),
    ("open github in browser", "open"),
    # close
    ("close notepad", "close"),
    ("close chrome", "close"),
    ("exit calculator", "close"),
    # play
    ("play believer on youtube", "play"),
    ("play lofi hip hop radio", "play"),
    ("play shape of you", "play"),
    # system
    ("take a screenshot", "system"),
    ("check system status cpu and battery", "system"),
    ("mute volume", "system"),
    ("increase volume", "system"),
    ("decrease volume", "system"),
    # reminder
    ("remind me to drink water at 5 pm", "reminder"),
    ("set a reminder for my meeting tomorrow", "reminder"),
    ("add a reminder to call mom", "reminder"),
    # realtime
    ("latest news about space exploration", "realtime"),
    ("search web for python 3.12 features", "realtime"),
    ("who won the cricket match yesterday", "realtime"),
    ("current stock price of apple", "realtime"),
    ("google search best laptops 2026", "realtime"),
    # general
    ("hello how are you", "general"),
    ("who created you", "general"),
    ("tell me a joke", "general"),
    ("what can you do", "general"),
    ("thank you very much", "general"),
    ("let us chat for a while", "general"),
    # exit
    ("exit assistant", "exit"),
    ("quit application", "exit"),
    ("goodbye see you later", "exit"),
    ("shut down assistant", "exit"),
]


class IntentClassifier:
    """Hybrid NLU intent classifier using rules + TF-IDF LogisticRegression."""

    def __init__(self) -> None:
        texts = [t for t, _ in _TRAINING_SAMPLES]
        labels = [lbl for _, lbl in _TRAINING_SAMPLES]
        self.pipeline: Pipeline = Pipeline(
            [
                ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True)),
                ("clf", LogisticRegression(max_iter=500, C=3.0)),
            ]
        )
        self.pipeline.fit(texts, labels)

    def classify(self, text: str) -> ClassifiedIntent:
        """Classify a single user query into an intent and cleaned payload."""
        raw = text.strip()
        lower = raw.lower()

        if not raw:
            return ClassifiedIntent("general", "", 1.0)

        # 1. Explicit high-precision NLU rules
        if re.fullmatch(r"(exit|quit|bye|goodbye|close assistant|shut down assistant)", lower):
            return ClassifiedIntent("exit", raw, 0.99)

        if any(k in lower for k in ("remind me", "set a reminder", "add reminder", "add a reminder", "reminder to")):
            return ClassifiedIntent("reminder", raw, 0.96)

        if re.search(r"\b(generate|create|draw|make)\b.*\b(image|picture|photo|art|wallpaper|illustration)\b", lower):
            return ClassifiedIntent("image_generate", raw, 0.96)

        if any(k in lower for k in ("recommend", "suggest")) and any(
            k in lower for k in ("song", "songs", "music", "track", "playlist")
        ):
            return ClassifiedIntent("song_recommend", raw, 0.96)

        if any(k in lower for k in ("what time", "current time", "time is it", "today's date", "current date", "what day is")):
            return ClassifiedIntent("time_date", raw, 0.95)

        if any(k in lower for k in ("weather", "temperature", "forecast", "is it raining")):
            return ClassifiedIntent("weather", raw, 0.94)

        if "wikipedia" in lower and not lower.startswith(("open ", "launch ", "start ", "close ")):
            return ClassifiedIntent("wikipedia", raw, 0.96)

        if any(k in lower for k in ("screenshot", "cpu usage", "ram usage", "battery", "system info", "system status", "volume")):
            return ClassifiedIntent("system", raw, 0.93)

        if lower.startswith(("open ", "launch ", "start ")):
            return ClassifiedIntent("open", raw, 0.95)

        if lower.startswith(("close ", "kill ", "terminate ")):
            return ClassifiedIntent("close", raw, 0.95)

        if lower.startswith("play "):
            return ClassifiedIntent("play", raw, 0.94)

        if lower.startswith(("search ", "google ", "look up ", "latest ", "news ")):
            return ClassifiedIntent("realtime", raw, 0.92)

        if lower.startswith(("who is ", "what is ", "where is ", "explain ", "define ")):
            # Encyclopedic questions route well to Wikipedia/Search
            return ClassifiedIntent("wikipedia", raw, 0.85)

        # 2. ML fallback via TF-IDF + LogisticRegression
        probs = self.pipeline.predict_proba([lower])[0]
        classes = self.pipeline.classes_
        best_idx = int(probs.argmax())
        intent = str(classes[best_idx])
        confidence = float(probs[best_idx])

        if confidence < 0.32:
            intent = "general"

        return ClassifiedIntent(intent=intent, query=raw, confidence=confidence)

    def split_and_classify(self, text: str) -> list[ClassifiedIntent]:
        """Split compound commands joined by 'and then' / ';' into individual intents."""
        parts = [p.strip() for p in re.split(r"\s*(?:;|and then)\s*", text) if p.strip()]
        if not parts:
            return [ClassifiedIntent("general", text, 1.0)]
        return [self.classify(p) for p in parts]
