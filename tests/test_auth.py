"""Tests for salted PBKDF2-SHA256 admin authentication."""

from __future__ import annotations

import pytest

from src.auth import hash_password, is_valid_hash_format, verify_password


def test_hash_and_verify_roundtrip() -> None:
    hashed = hash_password("StrongAdmin!2026")
    assert is_valid_hash_format(hashed) is True
    assert hashed.startswith("pbkdf2_sha256$600000$")
    assert verify_password("StrongAdmin!2026", hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_salts_are_unique_for_identical_passwords() -> None:
    hash_one = hash_password("SameSecurePass99")
    hash_two = hash_password("SameSecurePass99")
    assert hash_one != hash_two
    assert verify_password("SameSecurePass99", hash_one) is True
    assert verify_password("SameSecurePass99", hash_two) is True


def test_rejects_short_password_and_plaintext_hashes() -> None:
    with pytest.raises(ValueError):
        hash_password("short")

    assert is_valid_hash_format("plaintext_password") is False
    assert is_valid_hash_format("pbkdf2_sha256$10$abc$def") is False
    assert verify_password("plaintext_password", "plaintext_password") is False
    assert verify_password("", hash_password("ValidPass123")) is False
