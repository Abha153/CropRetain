"""
Optional Gemini fallback for questions the rule-based assistant cannot answer.

Off unless GEMINI_API_KEY is set. Only the question text and language code are
sent to Google -- no account, location or database data. Prices, weather and
forecasts never come from here; they stay with CropRetain's own services.
"""
import time
from collections import deque
from typing import Optional

import httpx

from app.config import settings, logger

SYSTEM_PROMPT = (
    "You are a farming assistant for Indian farmers. Reply only about agriculture, "
    "in the language of the question (language code given in brackets), in plain "
    "text of at most 90 words. Never state current prices, weather, pesticide or "
    "fertiliser doses, government scheme amounts, or guaranteed yields or profits. "
    "If you are unsure, say so and suggest the local Krishi Vigyan Kendra."
)
NOTICE = {
    "en": " (AI-generated answer. Please confirm with your local Krishi Vigyan Kendra.)",
    "hi": " (यह AI द्वारा बनाया गया उत्तर है। कृपया अपने स्थानीय कृषि विज्ञान केंद्र से पुष्टि करें।)",
}
MAX_QUESTION_CHARS = 500
_calls: dict = {}


def _allowed(key: str, limit: int) -> bool:
    """Sliding one-hour window, per process. Protects the API quota."""
    now = time.monotonic()
    calls = _calls.setdefault(key, deque())
    while calls and now - calls[0] > 3600:
        calls.popleft()
    if len(calls) >= limit:
        return False
    calls.append(now)
    return True


def ask(question: str, language: str, client_key: str) -> Optional[str]:
    """Return an answer with its AI notice, or None to use the rule-based reply."""
    question = question.strip()
    if not settings.gemini_api_key or not question or len(question) > MAX_QUESTION_CHARS:
        return None
    if not (_allowed(client_key, settings.gemini_per_ip_hourly) and _allowed("*", settings.gemini_hourly)):
        return None
    try:
        response = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent",
            headers={"x-goog-api-key": settings.gemini_api_key},  # header, so it never appears in URLs
            json={
                "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
                "contents": [{"role": "user", "parts": [{"text": f"[{language[:10]}] {question}"}]}],
            },
            timeout=10,
        )
        response.raise_for_status()
        parts = response.json()["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        logger.warning("gemini fallback failed: %s", type(exc).__name__)
        return None
    return text + NOTICE.get(language, NOTICE["en"]) if text else None
