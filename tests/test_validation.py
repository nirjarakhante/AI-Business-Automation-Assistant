"""Tests for lead input validation, sanitization, and mandatory privacy consent."""

from __future__ import annotations

from src.config import EXPERIENCE_LEVELS, INQUIRY_OPTIONS
from src.validation import escape_for_html, sanitize_text, validate_lead_submission


def test_valid_lead_submission_normalizes_fields() -> None:
    result = validate_lead_submission(
        full_name="  Aarav   Sharma ",
        email="Aarav.Sharma@Example.com ",
        phone=" +91 98765 43210 ",
        interested_course=INQUIRY_OPTIONS[0],
        experience_level=EXPERIENCE_LEVELS[0],
        message="Interested in learning more about the internship program.",
        consent_given=True,
    )
    assert result.is_valid is True
    assert result.errors == []
    assert result.cleaned_data is not None
    assert result.cleaned_data.full_name == "Aarav Sharma"
    assert result.cleaned_data.email == "aarav.sharma@example.com"
    assert result.cleaned_data.consent_given is True


def test_rejects_missing_privacy_consent() -> None:
    result = validate_lead_submission(
        full_name="Priya Nair",
        email="priya@example.com",
        phone="9876543210",
        interested_course=INQUIRY_OPTIONS[0],
        experience_level=EXPERIENCE_LEVELS[1],
        message="Please share official details for the upcoming batch.",
        consent_given=False,
    )
    assert result.is_valid is False
    assert any("Consent" in err or "Privacy" in err for err in result.errors)


def test_rejects_invalid_fields() -> None:
    result = validate_lead_submission(
        full_name="1234",
        email="not-an-email",
        phone="123",
        interested_course="Invented Course",
        experience_level="Unknown",
        message="Hi",
        consent_given=True,
    )
    assert result.is_valid is False
    assert len(result.errors) >= 6


def test_sanitization_and_html_escaping() -> None:
    cleaned = sanitize_text("Hello\x00World\x07")
    assert cleaned == "HelloWorld"
    escaped = escape_for_html('<script>alert("xss")</script>')
    assert "<script>" not in escaped
    assert "&lt;script&gt;" in escaped
