"""Real-time information retrieval: Time/Date, Wikipedia, Web Search, and Weather."""

from __future__ import annotations

import re
from datetime import datetime

import requests

from Backend.Config import Config


def get_current_time_and_date() -> str:
    """Return formatted local time and date."""
    now = datetime.now()
    return now.strftime("It is %I:%M %p on %A, %B %d, %Y.")


def search_wikipedia(query: str, sentences: int = 3) -> str:
    """Query Wikipedia summary cleanly with graceful error handling."""
    cleaned = re.sub(
        r"^(search\s+wikipedia\s+for|wikipedia|who\s+is|what\s+is|where\s+is|tell\s+me\s+about|explain|define)\s+",
        "",
        query.strip(),
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s+(on|from)\s+wikipedia$", "", cleaned, flags=re.IGNORECASE).strip(" ?.")
    if not cleaned:
        return "Please tell me what topic you would like me to look up on Wikipedia."

    try:
        import wikipedia

        wikipedia.set_lang("en")
        summary = wikipedia.summary(cleaned, sentences=sentences, auto_suggest=True)
        return f"According to Wikipedia ({cleaned}):\n{summary}"
    except Exception as exc:
        # Fallback to web search if Wikipedia disambiguation or offline error occurs
        web_fallback = search_web(cleaned, max_results=2)
        if web_fallback and "Unable to reach" not in web_fallback:
            return web_fallback
        return f"I could not retrieve a Wikipedia article for '{cleaned}' ({exc})."


def search_web(query: str, max_results: int = 3) -> str:
    """Perform a live web search using DuckDuckGo."""
    cleaned = re.sub(
        r"^(search\s+(?:the\s+)?web\s+for|google\s+search|google|search|look\s+up)\s+",
        "",
        query.strip(),
        flags=re.IGNORECASE,
    ).strip()
    if not cleaned:
        return "Please provide a search query."

    try:
        from duckduckgo_search import DDGS

        results = list(DDGS().text(cleaned, max_results=max_results))
        if not results:
            return f"No web results were found for '{cleaned}'."
        lines = [f"Web search results for '{cleaned}':"]
        for idx, item in enumerate(results, start=1):
            title = item.get("title", "Result")
            body = item.get("body", "").strip()
            href = item.get("href", "")
            lines.append(f"{idx}. {title}: {body}")
            if href:
                lines.append(f"   Source: {href}")
        return "\n".join(lines)
    except Exception as exc:
        return f"Unable to reach web search right now ({exc}). Please check your internet connection."


def get_weather(query: str) -> str:
    """Fetch current weather for a requested city or DEFAULT_CITY."""
    city_match = re.search(r"\b(?:in|for|at)\s+([a-zA-Z\s]+?)(?:\s+today|\s+now|\s+right now|\?|$)", query, re.IGNORECASE)
    city = city_match.group(1).strip() if city_match else Config.DEFAULT_CITY

    # 1. OpenWeatherMap if API key is configured
    if Config.WEATHER_API_KEY:
        try:
            resp = requests.get(
                "https://api.openweathermap.org/data/2.5/weather",
                params={"q": city, "appid": Config.WEATHER_API_KEY, "units": "metric"},
                timeout=8,
            )
            resp.raise_for_status()
            data = resp.json()
            desc = data["weather"][0]["description"].capitalize()
            temp = data["main"]["temp"]
            feels = data["main"]["feels_like"]
            humidity = data["main"]["humidity"]
            return (
                f"Weather in {data.get('name', city)}: {desc}, {temp}°C "
                f"(feels like {feels}°C), humidity {humidity}%."
            )
        except Exception:
            pass

    # 2. Keyless fallback using wttr.in JSON API
    try:
        resp = requests.get(
            f"https://wttr.in/{city}",
            params={"format": "j1"},
            headers={"User-Agent": "PersonalAIDesktopAssistant/1.0"},
            timeout=8,
        )
        resp.raise_for_status()
        data = resp.json()
        current = data["current_condition"][0]
        desc = current["weatherDesc"][0]["value"]
        temp_c = current["temp_C"]
        feels_c = current["FeelsLikeC"]
        humidity = current["humidity"]
        return (
            f"Weather in {city}: {desc}, {temp_c}°C "
            f"(feels like {feels_c}°C), humidity {humidity}%."
        )
    except Exception as exc:
        return f"Unable to fetch weather for {city} right now ({exc})."
