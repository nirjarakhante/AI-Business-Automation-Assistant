"""Secure admin authentication using salted PBKDF2-HMAC-SHA256 password hashing.

Never stores or compares plaintext passwords in source code or configuration files.
Run `python -m src.auth` locally to generate a password hash for `ADMIN_PASSWORD_HASH`.
"""

from __future__ import annotations

import argparse
import getpass
import hashlib
import hmac
import secrets

HASH_ALGORITHM = "pbkdf2_sha256"
PBKDF2_ITERATIONS = 600_000
SALT_BYTES = 16
MIN_PASSWORD_LENGTH = 8


def hash_password(password: str, iterations: int = PBKDF2_ITERATIONS) -> str:
    """Hash a plaintext password into `pbkdf2_sha256$<iterations>$<salt_hex>$<hash_hex>`."""
    if not password or len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(
            f"Admin password must be at least {MIN_PASSWORD_LENGTH} characters long."
        )
    if iterations < 100_000:
        raise ValueError("PBKDF2 iteration count must be at least 100,000.")

    salt = secrets.token_bytes(SALT_BYTES)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"{HASH_ALGORITHM}${iterations}${salt.hex()}${derived.hex()}"


def is_valid_hash_format(stored_hash: str) -> bool:
    """Validate that `stored_hash` matches the expected PBKDF2-SHA256 string format."""
    if not stored_hash or not isinstance(stored_hash, str):
        return False
    parts = stored_hash.strip().split("$")
    if len(parts) != 4:
        return False
    algorithm, iter_str, salt_hex, digest_hex = parts
    if algorithm != HASH_ALGORITHM:
        return False
    try:
        iterations = int(iter_str)
        if iterations < 100_000:
            return False
        bytes.fromhex(salt_hex)
        bytes.fromhex(digest_hex)
    except ValueError:
        return False
    return len(salt_hex) >= 16 and len(digest_hex) == 64


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a candidate password against a stored PBKDF2-SHA256 hash in constant time."""
    if not password or not is_valid_hash_format(stored_hash):
        return False

    _, iter_str, salt_hex, expected_hex = stored_hash.strip().split("$")
    iterations = int(iter_str)
    salt = bytes.fromhex(salt_hex)
    expected_digest = bytes.fromhex(expected_hex)

    candidate_digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations
    )
    return hmac.compare_digest(candidate_digest, expected_digest)


def main() -> None:
    """CLI utility to generate a salted PBKDF2-SHA256 hash for ADMIN_PASSWORD_HASH."""
    parser = argparse.ArgumentParser(
        description="Generate a salted PBKDF2-SHA256 hash for ADMIN_PASSWORD_HASH."
    )
    parser.add_argument(
        "--password",
        help="Optional password (omit to enter securely without echoing).",
        default=None,
    )
    args = parser.parse_args()

    password = args.password
    if password is None:
        password = getpass.getpass("Enter new Admin password (min 8 chars): ")
        confirm = getpass.getpass("Confirm Admin password: ")
        if password != confirm:
            raise SystemExit("Error: Passwords do not match.")

    try:
        generated = hash_password(password)
    except ValueError as exc:
        raise SystemExit(f"Error: {exc}") from exc

    print("\nCopy this line into your .env or Streamlit Secrets:")
    print(f"ADMIN_PASSWORD_HASH={generated}\n")


if __name__ == "__main__":
    main()
