"""Input validation, sanitization, and privacy consent checks for lead forms."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass

from src.config import EXPERIENCE_LEVELS, INQUIRY_OPTIONS

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
NAME_REGEX = re.compile(r"^[A-Za-z\s.'\-]{2,100}$")
CONTROL_CHARS_REGEX = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


@dataclass(frozen=True)
class ValidatedLead:
    """Normalized, sanitized lead payload ready for database storage."""

    full_name: str
    email: str
    phone: str
    interested_course: str
    experience_level: str
    message: str
    consent_given: bool


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a user-submitted lead form."""

    is_valid: bool
    errors: list[str]
    cleaned_data: ValidatedLead | None = None


def sanitize_text(value: str, max_length: int = 1000) -> str:
    """Strip control characters, collapse outer whitespace, and bound text length."""
    if not isinstance(value, str):
        return ""
    cleaned = CONTROL_CHARS_REGEX.sub("", value).strip()
    return cleaned[:max_length]


def escape_for_html(value: str) -> str:
    """Escape text safely for rendering inside HTML cards or email templates."""
    return html.escape(value or "", quote=True)


def normalize_phone(raw_phone: str) -> tuple[str, int]:
    """Normalize phone formatting and return (cleaned_display_value, digit_count)."""
    cleaned = re.sub(r"\s+", " ", sanitize_text(raw_phone, max_length=30))
    digits = re.sub(r"\D", "", cleaned)
    return cleaned, len(digits)


def validate_lead_submission(
    full_name: str,
    email: str,
    phone: str,
    interested_course: str,
    experience_level: str,
    message: str,
    consent_given: bool,
) -> ValidationResult:
    """Validate all lead fields plus explicit privacy consent before persistence."""
    errors: list[str] = []

    clean_name = re.sub(r"\s+", " ", sanitize_text(full_name, max_length=100))
    clean_email = sanitize_text(email, max_length=150).lower()
    clean_phone, phone_digits = normalize_phone(phone)
    clean_course = sanitize_text(interested_course, max_length=150)
    clean_exp = sanitize_text(experience_level, max_length=100)
    clean_message = sanitize_text(message, max_length=1500)

    if not clean_name:
        errors.append("Full name is required.")
    elif not NAME_REGEX.match(clean_name):
        errors.append(
            "Full name must be 2–100 characters and contain only letters, spaces, dots, hyphens, or apostrophes."
        )

    if not clean_email:
        errors.append("Email address is required.")
    elif not EMAIL_REGEX.match(clean_email):
        errors.append("Please enter a valid email address (e.g., name@example.com).")

    if not clean_phone:
        errors.append("Phone number is required.")
    elif not re.match(r"^[+\d\s\-()]{7,25}$", clean_phone) or not (7 <= phone_digits <= 15):
        errors.append("Phone number must contain 7 to 15 digits (optional +, spaces, or hyphens).")

    if clean_course not in INQUIRY_OPTIONS:
        errors.append("Please select a valid program or inquiry track.")

    if clean_exp not in EXPERIENCE_LEVELS:
        errors.append("Please select a valid experience level.")

    if len(clean_message) < 10:
        errors.append("Please provide a brief inquiry message (at least 10 characters).")

    if consent_given is not True:
        errors.append(
            "You must agree to the Privacy Notice & Data Storage Consent before submitting."
        )

    if errors:
        return ValidationResult(is_valid=False, errors=errors, cleaned_data=None)

    return ValidationResult(
        is_valid=True,
        errors=[],
        cleaned_data=ValidatedLead(
            full_name=clean_name,
            email=clean_email,
            phone=clean_phone,
            interested_course=clean_course,
            experience_level=clean_exp,
            message=clean_message,
            consent_given=True,
        ),
    )
