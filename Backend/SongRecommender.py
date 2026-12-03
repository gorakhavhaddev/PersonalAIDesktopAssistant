"""Chatbot Song Recommender System using NLU mood/genre/activity matching."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote_plus


@dataclass(frozen=True)
class Song:
    title: str
    artist: str
    mood: tuple[str, ...]
    genre: str
    language: str
    reason: str

    @property
    def youtube_url(self) -> str:
        query = quote_plus(f"{self.title} {self.artist} official audio")
        return f"https://www.youtube.com/results?search_query={query}"


SONG_CATALOG: list[Song] = [
    Song("Weightless", "Marconi Union", ("calm", "relax", "study", "sleep", "anxious", "stress"), "Ambient", "English", "Designed to lower stress and promote calm focus."),
    Song("River Flows in You", "Yiruma", ("calm", "study", "sad", "peaceful"), "Instrumental", "Instrumental", "Gentle piano melody ideal for studying or unwinding."),
    Song("Blinding Lights", "The Weeknd", ("happy", "party", "energetic", "drive", "workout"), "Synth-Pop", "English", "High-energy retro synth beat that lifts momentum."),
    Song("Believer", "Imagine Dragons", ("workout", "motivated", "energetic", "gym"), "Pop Rock", "English", "Driving percussion built for workouts and motivation."),
    Song("Happy", "Pharrell Williams", ("happy", "cheerful", "uplifting", "morning"), "Pop", "English", "Upbeat groove to boost a positive mood."),
    Song("Someone Like You", "Adele", ("sad", "heartbreak", "emotional"), "Soul / Pop", "English", "Expressive piano ballad for reflective moments."),
    Song("Lofi Hip Hop Radio - Chill Beats", "Lofi Girl", ("study", "focus", "coding", "calm", "chill"), "Lo-Fi", "Instrumental", "Steady, lyric-free beats great for deep work."),
    Song("Kun Faya Kun", "A.R. Rahman, Javed Ali, Mohit Chauhan", ("calm", "peaceful", "spiritual", "sad"), "Sufi", "Hindi", "Soulful composition that brings calm and clarity."),
    Song("Ilahi", "Arijit Singh", ("happy", "travel", "drive", "uplifting"), "Bollywood Indie", "Hindi", "Feel-good travel anthem with acoustic energy."),
    Song("Kesariya", "Arijit Singh", ("romantic", "happy", "chill"), "Bollywood Romantic", "Hindi", "Warm romantic melody with a soothing chorus."),
    Song("Zinda", "Siddharth Mahadevan", ("workout", "motivated", "energetic", "gym"), "Rock / Bollywood", "Hindi", "Powerful motivational track for high-intensity effort."),
    Song("Levitating", "Dua Lipa", ("party", "happy", "dance", "energetic"), "Disco-Pop", "English", "Infectious dance-pop rhythm for upbeat moods."),
    Song("Sunflower", "Post Malone & Swae Lee", ("chill", "happy", "drive", "relaxed"), "Hip-Hop / Pop", "English", "Laid-back, sunny vibe for casual listening."),
    Song("Clair de Lune", "Claude Debussy", ("study", "sleep", "calm", "classical"), "Classical", "Instrumental", "Timeless classical piano piece for quiet concentration."),
]

MOOD_SYNONYMS: dict[str, tuple[str, ...]] = {
    "happy": ("happy", "joy", "cheerful", "good", "great", "upbeat", "smile"),
    "sad": ("sad", "down", "low", "lonely", "heartbreak", "depressed", "blue", "cry"),
    "calm": ("calm", "relax", "relaxed", "chill", "peaceful", "soothing", "stress", "anxious"),
    "study": ("study", "focus", "coding", "work", "read", "concentration", "lofi", "lo-fi"),
    "workout": ("workout", "gym", "run", "running", "exercise", "motivated", "pump", "energy", "energetic"),
    "party": ("party", "dance", "club", "celebrate", "fun"),
    "romantic": ("romantic", "love", "date"),
    "travel": ("travel", "drive", "roadtrip", "road trip"),
}


class SongRecommender:
    """NLU-driven song recommendation engine."""

    def detect_preferences(self, query: str) -> tuple[set[str], str | None]:
        lower = query.lower()
        detected_moods: set[str] = set()
        for mood, keywords in MOOD_SYNONYMS.items():
            if any(kw in lower for kw in keywords):
                detected_moods.add(mood)

        language: str | None = None
        if "hindi" in lower or "bollywood" in lower:
            language = "Hindi"
        elif "english" in lower:
            language = "English"
        elif "instrumental" in lower or "classical" in lower or "lofi" in lower:
            language = "Instrumental"

        return detected_moods, language

    def recommend(self, query: str, limit: int = 3) -> list[Song]:
        """Score and return top matching songs for a user query."""
        moods, language = self.detect_preferences(query)
        lower = query.lower()

        scored: list[tuple[int, Song]] = []
        for song in SONG_CATALOG:
            score = 0
            if language and song.language.lower() == language.lower():
                score += 4
            for m in moods:
                if m in song.mood:
                    score += 5
            if song.genre.lower() in lower:
                score += 4
            if song.artist.lower() in lower:
                score += 6
            if score > 0:
                scored.append((score, song))

        if not scored:
            # Default balanced picks across moods
            return SONG_CATALOG[:limit]

        scored.sort(key=lambda item: item[0], reverse=True)
        return [song for _, song in scored[:limit]]

    def format_recommendation_response(self, query: str, limit: int = 3) -> str:
        """Return a clean human-readable song recommendation response."""
        moods, language = self.detect_preferences(query)
        songs = self.recommend(query, limit=limit)

        context_parts = []
        if moods:
            context_parts.append(", ".join(sorted(moods)))
        if language:
            context_parts.append(language)
        context_label = f" ({', '.join(context_parts)})" if context_parts else ""

        lines = [f"Here are my top song recommendations{context_label}:"]
        for idx, song in enumerate(songs, start=1):
            lines.append(
                f"{idx}. {song.title} — {song.artist} [{song.genre} | {song.language}]\n"
                f"   Why: {song.reason}\n"
                f"   Listen: {song.youtube_url}"
            )
        lines.append("\nTip: Say 'play <song name>' to open it directly on YouTube.")
        return "\n".join(lines)
