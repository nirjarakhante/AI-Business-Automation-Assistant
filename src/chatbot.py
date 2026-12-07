"""Groq-powered AI assistant using the OpenAI-compatible Chat Completions API."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from groq import Groq

from src.config import (
    build_knowledge_base_prompt,
    diagnose_groq_config,
    is_placeholder_secret,
    load_settings,
)

EMAIL_SCRUB_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_SCRUB_RE = re.compile(r"(?:\+?\d[\s\-()]?){7,15}")


@dataclass(frozen=True)
class ChatResponse:
    """Structured result returned by `GroqAssistant.ask` or `test_connection`."""

    success: bool
    reply_text: str
    error_type: str | None = None


def redact_pii_for_logging(text: str) -> str:
    """Redact emails and phone numbers before opt-in anonymized chat logging."""
    scrubbed = EMAIL_SCRUB_RE.sub("[REDACTED_EMAIL]", text or "")
    scrubbed = PHONE_SCRUB_RE.sub("[REDACTED_PHONE]", scrubbed)
    return scrubbed[:2000]


class GroqAssistant:
    """Wrapper around `groq.Groq` for multi-turn course/business Q&A."""

    def __init__(
        self,
        api_key: str,
        model_name: str = "llama-3.3-70b-versatile",
        system_instruction: str | None = None,
        client: Any | None = None,
    ) -> None:
        self.api_key = (api_key or "").strip().strip('"').strip("'")
        self.model_name = (model_name or "llama-3.3-70b-versatile").strip()
        self.system_instruction = system_instruction or build_knowledge_base_prompt()
        self._client = client

    @property
    def is_configured(self) -> bool:
        """Return True if an injected client or a real (non-placeholder) API key is present."""
        if self._client is not None:
            return True
        return bool(self.api_key) and not is_placeholder_secret(self.api_key)

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = Groq(api_key=self.api_key)
        return self._client

    def test_connection(self) -> ChatResponse:
        """Verify live Groq API connectivity without exposing credentials."""
        if not self.api_key and self._client is None:
            return ChatResponse(
                success=False,
                reply_text="No GROQ_API_KEY is loaded from .env, environment, or Streamlit Secrets.",
                error_type="missing_api_key",
            )
        if self._client is None and is_placeholder_secret(self.api_key):
            return ChatResponse(
                success=False,
                reply_text="GROQ_API_KEY is still set to a template placeholder value.",
                error_type="placeholder_api_key",
            )

        try:
            response = self._get_client().chat.completions.create(
                model=self.model_name,
                messages=[{"role": "user", "content": "Reply with the single word: OK"}],
                max_tokens=5,
            )
            reply = (response.choices[0].message.content or "").strip()
            if not reply:
                return ChatResponse(
                    success=False,
                    reply_text="Connected to Groq API, but received an empty response.",
                    error_type="empty_response",
                )
            return ChatResponse(
                success=True,
                reply_text=f"Groq API connection verified (model: {self.model_name}).",
            )
        except Exception as exc:
            return self._format_api_error(exc, api_key=self.api_key)

    def ask(
        self,
        user_message: str,
        history_fallback: list[dict[str, str]] | None = None,
    ) -> ChatResponse:
        """Send a user message and recent conversation context to Groq."""
        cleaned_prompt = (user_message or "").strip()
        if not cleaned_prompt:
            return ChatResponse(
                success=False,
                reply_text="Please enter a question before sending.",
                error_type="empty_input",
            )

        if self._client is None and is_placeholder_secret(self.api_key):
            return ChatResponse(
                success=False,
                reply_text=(
                    "The AI Chatbot cannot connect because `GROQ_API_KEY` still contains a "
                    "template placeholder. Replace it with your real Groq API key in `.env` "
                    "or Streamlit Secrets."
                ),
                error_type="placeholder_api_key",
            )

        if not self.is_configured:
            return ChatResponse(
                success=False,
                reply_text=(
                    "The AI Chatbot is not configured yet because `GROQ_API_KEY` is missing. "
                    "Add your Groq API key to `.env` (local) or Streamlit Secrets (cloud) "
                    "to enable live AI responses."
                ),
                error_type="missing_api_key",
            )

        messages = [{"role": "system", "content": self.system_instruction}]
        recent_history = (history_fallback or [])[-6:]
        for turn in recent_history:
            role = turn.get("role")
            content = (turn.get("content") or "").strip()
            if role in {"user", "assistant"} and content and not (
                role == "user" and content == cleaned_prompt
            ):
                messages.append({"role": role, "content": content})
        messages.append({"role": "user", "content": cleaned_prompt})

        try:
            response = self._get_client().chat.completions.create(
                model=self.model_name,
                messages=messages,
            )
            reply = (response.choices[0].message.content or "").strip()
            if not reply:
                return ChatResponse(
                    success=False,
                    reply_text="Groq returned an empty response. Please try rephrasing your question.",
                    error_type="empty_response",
                )
            return ChatResponse(success=True, reply_text=reply)
        except Exception as exc:
            return self._format_api_error(exc, api_key=self.api_key)

    @staticmethod
    def _format_api_error(exc: Exception, api_key: str = "") -> ChatResponse:
        """Convert API exceptions into safe, non-leaky user diagnostics."""
        raw = str(exc)
        if api_key:
            raw = raw.replace(api_key, "[REDACTED_KEY]")
        err_str = raw.lower()

        if any(term in err_str for term in ("api key", "401", "403", "unauthorized", "permission")):
            return ChatResponse(
                success=False,
                reply_text=(
                    "Authentication with the Groq API failed. Please verify that your "
                    "`GROQ_API_KEY` in `.env` or Streamlit Secrets is valid and active."
                ),
                error_type="auth_error",
            )
        if "404" in err_str or "not found" in err_str or "unsupported" in err_str:
            return ChatResponse(
                success=False,
                reply_text=(
                    "The configured Groq model was not found or is unsupported. "
                    "Check `GROQ_MODEL` in `.env` or Streamlit Secrets."
                ),
                error_type="model_error",
            )
        if any(term in err_str for term in ("429", "quota", "rate", "resource_exhausted")):
            return ChatResponse(
                success=False,
                reply_text="Groq API rate limit or quota reached. Please wait a moment and try again.",
                error_type="rate_limit",
            )
        return ChatResponse(
            success=False,
            reply_text=(
                "Unable to reach the Groq AI service right now. "
                f"Diagnostic ({type(exc).__name__}): {raw[:220]}"
            ),
            error_type="api_error",
        )


def run_safe_diagnostic(check_live: bool = True) -> int:
    """Print a key-safe Groq configuration and optional live connectivity report."""
    diag = diagnose_groq_config()
    print("=== Groq Configuration Diagnostic (Key Masked) ===")
    print(f"Expected .env path : {diag['env_file_path']}")
    print(f".env exists        : {diag['env_file_exists']}")
    print(f"secrets.toml exists: {diag['secrets_toml_exists']}")
    print(f"Active source      : {diag['active_source']}")
    print(f"Configured model   : {diag['model']}")
    print(f"Key format / length: {diag['key_format']} ({diag['key_length']} chars)")
    print(f"Real key loaded    : {diag['key_configured']}")

    if not check_live:
        return 0 if diag["key_configured"] else 1

    settings = load_settings()
    assistant = GroqAssistant(
        api_key=settings.groq_api_key,
        model_name=settings.groq_model,
    )
    res = assistant.test_connection()
    print(f"Live API check     : {'PASS' if res.success else 'FAIL'} - {res.reply_text}")
    return 0 if res.success else 1


if __name__ == "__main__":
    raise SystemExit(run_safe_diagnostic(check_live=True))
