"""Groq LLM client for chat completions."""

from typing import Any, Optional
import requests

from config import Config


class LLMError(Exception):
    """Raised when the LLM provider request fails."""


class LLMClient:
    """Chat completion client backed by Groq."""

    def __init__(
        self,
        timeout_seconds: Optional[int] = None,
    ) -> None:
        self.timeout_seconds = timeout_seconds or Config.LLM_TIMEOUT_SECONDS

    def generate(
        self, messages: list[dict[str, str]], temperature: float = 0.2
    ) -> tuple[str, str]:
        """Generate a completion from Groq.

        Returns:
            Tuple of (answer_text, provider_label).
        """
        api_key = Config.GROQ_API_KEY
        if not api_key or api_key.startswith("your_"):
            raise LLMError("Groq API key is not configured.")

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": Config.GROQ_MODEL,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": 1024,
        }

        try:
            response = requests.post(
                Config.GROQ_BASE_URL,
                headers=headers,
                json=payload,
                timeout=self.timeout_seconds,
            )
        except requests.Timeout as exc:
            raise LLMError(
                f"Groq request timed out after {self.timeout_seconds}s."
            ) from exc
        except requests.RequestException as exc:
            raise LLMError(f"Groq network error: {exc}") from exc

        if response.status_code == 429:
            raise LLMError(
                "Groq rate limit or free-tier quota exceeded (HTTP 429)."
            )
        if response.status_code in (401, 403):
            raise LLMError(
                f"Groq authentication failed (HTTP {response.status_code}). Check your API key."
            )
        if response.status_code >= 500:
            raise LLMError(
                f"Groq service unavailable (HTTP {response.status_code})."
            )
        if not response.ok:
            detail = response.text[:200]
            raise LLMError(
                f"Groq error (HTTP {response.status_code}): {detail}"
            )

        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            raise LLMError("Groq returned an empty response.")

        content = (choices[0].get("message") or {}).get("content", "").strip()
        if not content:
            raise LLMError("Groq returned empty message content.")

        return content, "groq"
