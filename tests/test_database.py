"""Tests for DatabaseRepository across local SQLite CRUD and Supabase PostgreSQL logic."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.config import EXPERIENCE_LEVELS, INQUIRY_OPTIONS
from src.database import DatabaseRepository


def test_sqlite_crud_and_sql_injection_safety(tmp_path: Path) -> None:
    db_path = tmp_path / "test_leads.db"
    repo = DatabaseRepository(backend="sqlite", sqlite_path=str(db_path))
    repo.init_schema()

    ok, msg = repo.health_check()
    assert ok is True
    assert "SQLite" in msg

    created = repo.create_lead(
        lead_id="LD-20261205-TEST01",
        full_name="Rohan Kulkarni",
        email="rohan@example.com",
        phone="+91 99887 76655",
        interested_course=INQUIRY_OPTIONS[0],
        experience_level=EXPERIENCE_LEVELS[0],
        message="Looking forward to program details.",
        consent_given=True,
        email_status="sent",
    )
    assert created["lead_id"] == "LD-20261205-TEST01"
    assert created["consent_given"] is True
    assert created["status"] == "New"

    # Search and SQL-injection payload must not break or drop table
    assert len(repo.list_leads("Rohan")) == 1
    assert repo.list_leads("'; DROP TABLE leads; --") == []
    assert len(repo.list_leads()) == 1

    # Update status and email status
    assert repo.update_lead_status("LD-20261205-TEST01", "Qualified") is True
    assert repo.update_lead_email_status("LD-20261205-TEST01", "failed", "SMTP timeout") is True
    fetched = repo.get_lead_by_id("LD-20261205-TEST01")
    assert fetched is not None
    assert fetched["status"] == "Qualified"
    assert fetched["email_status"] == "failed"
    assert fetched["email_error"] == "SMTP timeout"

    # Delete (privacy erasure)
    assert repo.delete_lead("LD-20261205-TEST01") is True
    assert repo.get_lead_by_id("LD-20261205-TEST01") is None


def test_chat_logs_enforce_opt_in_consent(tmp_path: Path) -> None:
    repo = DatabaseRepository(backend="sqlite", sqlite_path=str(tmp_path / "chat.db"))
    repo.init_schema()

    saved_without_consent = repo.log_chat_interaction(
        session_id="anon-1",
        user_query="Hello",
        assistant_reply="Hi",
        model_used="llama-3.3-70b-versatile",
        consent_given=False,
    )
    assert saved_without_consent is False
    assert repo.count_chat_logs() == 0

    saved_with_consent = repo.log_chat_interaction(
        session_id="anon-1",
        user_query="What is Codenixia?",
        assistant_reply="Codenixia is based in Pune.",
        model_used="llama-3.3-70b-versatile",
        consent_given=True,
    )
    assert saved_with_consent is True
    assert repo.count_chat_logs() == 1


def test_postgres_backend_requires_url_and_adapts_placeholders() -> None:
    with pytest.raises(ValueError):
        DatabaseRepository(backend="postgres", database_url="")

    pg_repo = DatabaseRepository(
        backend="postgres",
        database_url="postgresql://user:pass@aws-0-ap-south-1.pooler.supabase.com:6543/postgres",
    )
    assert "sslmode=require" in pg_repo.database_url
    assert pg_repo.is_production_persistent is True
    assert "Supabase PostgreSQL" in pg_repo.backend_label
    assert pg_repo._prepare_sql("SELECT * FROM leads WHERE lead_id = ?") == (
        "SELECT * FROM leads WHERE lead_id = %s"
    )

    local_pg = DatabaseRepository(
        backend="postgres",
        database_url="postgresql://user:pass@localhost:5432/postgres",
    )
    assert "sslmode=" not in local_pg.database_url

    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_cur.fetchone.return_value = {"ok": 1}
    mock_conn.cursor.return_value = mock_cur

    with patch("psycopg.connect", return_value=mock_conn) as mock_connect:
        ok, msg = pg_repo.health_check()
        assert ok is True
        assert "Supabase PostgreSQL" in msg
        mock_connect.assert_called_once()


def test_sqlite_migration_preserves_existing_rows(tmp_path: Path) -> None:
    import sqlite3

    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        """
        CREATE TABLE leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id TEXT NOT NULL UNIQUE,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT NOT NULL,
            interested_course TEXT NOT NULL,
            experience_level TEXT NOT NULL,
            message TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'New',
            email_status TEXT NOT NULL DEFAULT 'not_configured',
            email_error TEXT NOT NULL DEFAULT '',
            consent_given INTEGER NOT NULL DEFAULT 1,
            consent_timestamp TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        INSERT INTO leads (
            lead_id, full_name, email, phone, interested_course,
            experience_level, message, status, email_status, email_error,
            consent_given, consent_timestamp, created_at, updated_at
        ) VALUES (
            'LD-LEGACY-001', 'Legacy Student', 'legacy@example.com', '9876543210',
            'Codenixia AI / LLM / Automation Internship Program', 'Student / Fresher',
            'Existing registration', 'New', 'not_configured', '',
            1, '2026-12-01T00:00:00Z', '2026-12-01T00:00:00Z', '2026-12-01T00:00:00Z'
        )
        """
    )
    conn.commit()
    conn.close()

    repo = DatabaseRepository(backend="sqlite", sqlite_path=str(db_path))
    repo.init_schema()

    migrated = repo.get_lead_by_id("LD-LEGACY-001")
    assert migrated is not None
    assert migrated["full_name"] == "Legacy Student"
    assert migrated["student_email_status"] == "not_configured"
    assert migrated["admin_email_status"] == "not_configured"

