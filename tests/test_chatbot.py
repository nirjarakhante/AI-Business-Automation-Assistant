"""Tests for Groq chatbot wrapper, config diagnostics, knowledge grounding, and PII redaction."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

from src.chatbot import GroqAssistant, redact_pii_for_logging
from src.config import (
    build_knowledge_base_prompt,
    diagnose_groq_config,
    is_placeholder_secret,
)


def _mock_completion(content: str = "Codenixia is based in Pune.") -> SimpleNamespace:
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
    )


def test_missing_and_placeholder_api_keys_are_handled_safely() -> None:
    assistant = GroqAssistant(api_key="")
    res = assistant.ask("What is Codenixia?")
    assert res.success is False
    assert res.error_type == "missing_api_key"
    assert "GROQ_API_KEY" in res.reply_text

    placeholder_assistant = GroqAssistant(api_key="your_groq_api_key_here")
    assert placeholder_assistant.is_configured is False
    res_ph = placeholder_assistant.ask("Hello")
    assert res_ph.success is False
    assert res_ph.error_type == "placeholder_api_key"
    assert is_placeholder_secret("your_groq_api_key_here") is True
    assert is_placeholder_secret("gsk_test-key") is False
    assert GroqAssistant(api_key="gsk_test-key").is_configured is True


def test_diagnose_groq_config_masks_secret_and_reports_format(monkeypatch) -> None:
    fake_key = "gsk_" + ("SecretChar" * 5)
    monkeypatch.setenv("GROQ_API_KEY", fake_key)
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")

    diag = diagnose_groq_config()
    assert diag["key_configured"] is True
    assert diag["is_placeholder"] is False
    assert diag["key_length"] == len(fake_key)
    assert diag["key_format"] == "groq_key"
    assert diag["model"] == "openai/gpt-oss-120b"
    assert fake_key not in str(diag)


def test_mocked_groq_chat_completions_and_local_conversation_history() -> None:
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_completion()

    assistant = GroqAssistant(
        api_key="gsk_test-key",
        model_name="openai/gpt-oss-120b",
        client=mock_client,
    )
    probe = assistant.test_connection()
    assert probe.success is True
    assert "openai/gpt-oss-120b" in probe.reply_text

    history = [
        {"role": "user", "content": "Tell me about Codenixia"},
        {"role": "assistant", "content": "Codenixia is based in Pune."},
        {"role": "user", "content": "What is its location?"},
    ]
    res = assistant.ask("What is its location?", history_fallback=history)

    assert res.success is True
    assert "Codenixia" in res.reply_text
    call_kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert call_kwargs["model"] == "openai/gpt-oss-120b"
    messages = call_kwargs["messages"]
    assert messages[0]["role"] == "system"
    assert messages[1:] == history[:2] + [history[-1]]
    assert "NEVER invent" in messages[0]["content"]


def test_error_redaction_never_leaks_api_key() -> None:
    secret_key = "gsk_" + ("Z" * 50)
    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = RuntimeError(
        f"Unexpected upstream failure for key {secret_key}"
    )

    assistant = GroqAssistant(api_key=secret_key, client=mock_client)
    res = assistant.ask("Hello")
    assert res.success is False
    assert secret_key not in res.reply_text
    assert "[REDACTED_KEY]" in res.reply_text


def test_empty_response_is_reported() -> None:
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_completion("")

    res = GroqAssistant(api_key="gsk_test-key", client=mock_client).ask("Hello")
    assert res.success is False
    assert res.error_type == "empty_response"


def test_pii_redaction_and_knowledge_base_no_hallucination_rules() -> None:
    scrubbed = redact_pii_for_logging(
        "Contact me at student@example.com or +91 98765 43210."
    )
    assert "student@example.com" not in scrubbed
    assert "98765" not in scrubbed
    assert "[REDACTED_EMAIL]" in scrubbed
    assert "[REDACTED_PHONE]" in scrubbed

    kb_prompt = build_knowledge_base_prompt()
    assert "Codenixia" in kb_prompt
    assert "Pune" in kb_prompt
    assert "Placeholder" in kb_prompt
    assert "NEVER invent, guess, or fabricate course fees" in kb_prompt
