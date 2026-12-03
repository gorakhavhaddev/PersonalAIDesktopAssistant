"""General conversational AI module with LLM API support and AIML fallback."""

from __future__ import annotations

import requests

from Backend.AIMLEngine import AIMLEngine
from Backend.Config import Config
from Backend.StateManager import load_chat_history


class ChatbotEngine:
    """Routes general conversation through LLM APIs if configured, else AIML/local NLU."""

    def __init__(self) -> None:
        self.aiml = AIMLEngine()

    def _system_prompt(self) -> str:
        return (
            f"You are {Config.ASSISTANT_NAME}, a helpful Personal AI Desktop Assistant "
            f"assisting {Config.USER_NAME} on Windows. Keep responses concise, clear, "
            f"and suitable for both reading and text-to-speech playback."
        )

    def _call_groq(self, query: str) -> str | None:
        if not Config.GROQ_API_KEY:
            return None
        history = load_chat_history()[-6:]
        messages = [{"role": "system", "content": self._system_prompt()}]
        for item in history:
            role = item.get("role", "user")
            if role in ("user", "assistant"):
                messages.append({"role": role, "content": item.get("content", "")})
        messages.append({"role": "user", "content": query})

        resp = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {Config.GROQ_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": Config.GROQ_MODEL,
                "messages": messages,
                "temperature": 0.6,
                "max_tokens": 512,
            },
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"].strip()

    def _call_gemini(self, query: str) -> str | None:
        if not Config.GEMINI_API_KEY:
            return None
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{Config.GEMINI_MODEL}:generateContent"
        )
        resp = requests.post(
            url,
            params={"key": Config.GEMINI_API_KEY},
            json={
                "system_instruction": {"parts": [{"text": self._system_prompt()}]},
                "contents": [{"parts": [{"text": query}]}],
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()

    def _call_openai(self, query: str) -> str | None:
        if not Config.OPENAI_API_KEY:
            return None
        resp = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {Config.OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": Config.OPENAI_MODEL,
                "messages": [
                    {"role": "system", "content": self._system_prompt()},
                    {"role": "user", "content": query},
                ],
                "temperature": 0.6,
                "max_tokens": 512,
            },
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"].strip()

    def reply(self, query: str) -> str:
        """Return an AI response using AIML exact match first, then LLM APIs, then offline fallback."""
        lower = query.lower().strip()

        if "joke" in lower:
            try:
                import pyjokes

                return pyjokes.get_joke()
            except Exception:
                return "Why do programmers prefer dark mode? Because light attracts bugs!"

        # Try configured cloud LLMs (Groq -> Gemini -> OpenAI)
        for provider in (self._call_groq, self._call_gemini, self._call_openai):
            try:
                answer = provider(query)
                if answer:
                    return answer
            except Exception:
                continue

        # AIML knowledge base response
        aiml_reply = self.aiml.respond(query)
        if aiml_reply:
            return aiml_reply

        return (
            f"I heard: '{query}'. Right now I am running in offline/local NLU mode without an "
            f"external LLM API key configured in .env. You can ask me for the time, Wikipedia "
            f"topics, web searches, weather, song recommendations, desktop automation, or add a "
            f"GROQ_API_KEY / GEMINI_API_KEY / OPENAI_API_KEY in .env for full generative dialogue."
        )
