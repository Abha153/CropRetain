import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import get_db
from app.main import app
from app.services import gemini_advisor

QUESTION = {"question": "zzzz qqqq", "language": "en"}  # matches no rule


@pytest.fixture()
def client(monkeypatch):
    app.dependency_overrides[get_db] = lambda: None  # this path never queries
    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    gemini_advisor._calls.clear()
    yield TestClient(app)
    app.dependency_overrides.pop(get_db, None)


def _reply(monkeypatch, status=200):
    sent = []

    def post(url, **kwargs):
        sent.append((url, kwargs))
        body = {"candidates": [{"content": {"parts": [{"text": "Rotate crops."}]}}]}
        return httpx.Response(status, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr(gemini_advisor.httpx, "post", post)
    return sent


def test_unknown_question_gets_labelled_ai_answer(client, monkeypatch):
    sent = _reply(monkeypatch)
    body = client.post("/assistant/ask", json=QUESTION).json()
    assert body["ai_generated"] is True
    assert body["answer"].startswith("Rotate crops.") and "AI-generated" in body["answer"]
    assert "test-key" not in sent[0][0]


@pytest.mark.parametrize("setup", ["no_key", "api_error", "over_limit"])
def test_falls_back_to_rule_based_reply(client, monkeypatch, setup):
    sent = _reply(monkeypatch, status=500 if setup == "api_error" else 200)
    if setup == "no_key":
        monkeypatch.setattr(settings, "gemini_api_key", "")
    if setup == "over_limit":
        monkeypatch.setattr(settings, "gemini_per_ip_hourly", 0)
    body = client.post("/assistant/ask", json=QUESTION).json()
    assert "ai_generated" not in body and body["answer"]
    assert bool(sent) == (setup == "api_error")
