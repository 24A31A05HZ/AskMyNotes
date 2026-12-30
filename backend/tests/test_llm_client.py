"""Tests for Groq LLMClient behavior and error handling."""

from unittest.mock import MagicMock, patch
import pytest
import requests

from config import Config
from rag.llm_client import LLMClient, LLMError


def _mock_response(status_code: int, json_data=None, text: str = ""):
    resp = MagicMock()
    resp.status_code = status_code
    resp.ok = 200 <= status_code < 300
    resp.text = text
    resp.json.return_value = json_data or {}
    return resp


def test_groq_success(monkeypatch):
    monkeypatch.setattr(Config, "GROQ_API_KEY", "gsk_test_key")

    client = LLMClient()
    ok_resp = _mock_response(
        200, {"choices": [{"message": {"content": "Answer from Groq [doc.pdf, p. 1]"}}]}
    )

    with patch("rag.llm_client.requests.post", return_value=ok_resp) as mock_post:
        answer, provider = client.generate([{"role": "user", "content": "Hi"}])

    assert "Answer from Groq" in answer
    assert provider == "groq"
    assert mock_post.call_count == 1


def test_groq_missing_api_key_raises_llm_error(monkeypatch):
    monkeypatch.setattr(Config, "GROQ_API_KEY", "")

    client = LLMClient()
    with pytest.raises(LLMError, match="not configured"):
        client.generate([{"role": "user", "content": "Hi"}])


def test_groq_rate_limit_raises_llm_error(monkeypatch):
    monkeypatch.setattr(Config, "GROQ_API_KEY", "gsk_test_key")

    client = LLMClient()
    rate_limited = _mock_response(429, text="rate limit")

    with patch("rag.llm_client.requests.post", return_value=rate_limited):
        with pytest.raises(LLMError, match="HTTP 429"):
            client.generate([{"role": "user", "content": "Hi"}])


def test_groq_timeout_raises_llm_error(monkeypatch):
    monkeypatch.setattr(Config, "GROQ_API_KEY", "gsk_test_key")

    client = LLMClient()

    with patch(
        "rag.llm_client.requests.post",
        side_effect=requests.Timeout("timed out"),
    ):
        with pytest.raises(LLMError, match="timed out"):
            client.generate([{"role": "user", "content": "Hi"}])
