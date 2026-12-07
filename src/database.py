"""Dual-backend database repository supporting Supabase PostgreSQL and local SQLite.

- Production / Cloud: Uses Supabase PostgreSQL via `psycopg` when `DATABASE_URL`
  is configured (`DB_BACKEND=auto` or `postgres`).
- Local Development / Testing: Uses local SQLite (`sqlite3`) when `DATABASE_URL`
  is unset or `DB_BACKEND=sqlite`.

All queries strictly use parameterized placeholders to prevent SQL injection.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from src.config import AppSettings, LEAD_STATUSES, load_settings


def utc_now_iso() -> str:
    """Return the current UTC timestamp formatted as ISO-8601."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize_row(row: dict[str, Any]) -> dict[str, Any]:
    """Normalize PostgreSQL and SQLite row types into consistent Python types."""
    normalized = dict(row)
    if "consent_given" in normalized:
        normalized["consent_given"] = bool(normalized["consent_given"])
    for ts_field in ("consent_timestamp", "created_at", "updated_at"):
        val = normalized.get(ts_field)
        if isinstance(val, datetime):
            normalized[ts_field] = val.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return normalized


class DatabaseRepository:
    """Unified CRUD repository for leads and opt-in anonymized chat logs."""

    def __init__(
        self,
        backend: str = "sqlite",
        database_url: str = "",
        sqlite_path: str = "data/leads.db",
    ) -> None:
        self.backend = backend.lower()
        if self.backend not in ("postgres", "sqlite"):
            raise ValueError(f"Unsupported database backend: {backend}")
        if self.backend == "postgres" and not database_url:
            raise ValueError(
                "DATABASE_URL is required when using the PostgreSQL backend."
            )
        self.database_url = self._ensure_ssl(database_url) if self.backend == "postgres" else database_url
        self.sqlite_path = sqlite_path

    @staticmethod
    def _ensure_ssl(database_url: str) -> str:
        """Ensure remote PostgreSQL connections enforce SSL (`sslmode=require`)."""
        url = (database_url or "").strip()
        if not url or "sslmode=" in url:
            return url
        if "localhost" in url or "127.0.0.1" in url:
            return url
        separator = "&" if "?" in url else "?"
        return f"{url}{separator}sslmode=require"

    @classmethod
    def from_settings(cls, settings: AppSettings | None = None) -> DatabaseRepository:
        """Construct a repository from application settings and initialize schema."""
        cfg = settings or load_settings()
        repo = cls(
            backend=cfg.active_db_backend,
            database_url=cfg.database_url,
            sqlite_path=cfg.sqlite_path,
        )
        repo.init_schema()
        return repo

    @property
    def is_production_persistent(self) -> bool:
        """Return True when backed by centralized Supabase PostgreSQL."""
        return self.backend == "postgres"

    @property
    def backend_label(self) -> str:
        """Human-readable label describing the active persistence engine."""
        if self.backend == "postgres":
            return "Supabase PostgreSQL (Centralized Production DB)"
        return "Local SQLite (Local Dev / Testing Only)"

    @contextmanager
    def _connection(self) -> Iterator[Any]:
        """Yield a transactional database connection for the configured backend."""
        if self.backend == "postgres":
            import psycopg
            from psycopg.rows import dict_row

            conn = psycopg.connect(
                self.database_url,
                row_factory=dict_row,
                connect_timeout=10,
            )
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
        else:
            db_file = Path(self.sqlite_path)
            db_file.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(db_file), timeout=10)
            conn.row_factory = sqlite3.Row
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def _prepare_sql(self, query: str) -> str:
        """Adapt `?` parameter placeholders to `%s` when running against PostgreSQL."""
        if self.backend == "postgres":
            return query.replace("?", "%s")
        return query

    def _execute(
        self,
        conn: Any,
        query: str,
        params: tuple[Any, ...] = (),
    ) -> Any:
        """Execute a parameterized query cleanly across SQLite and psycopg."""
        sql = self._prepare_sql(query)
        if self.backend == "postgres":
            cur = conn.cursor()
            cur.execute(sql, params)
            return cur
        return conn.execute(sql, params)

    def init_schema(self) -> None:
        """Create `leads` and `chat_logs` tables and indexes idempotently."""
        if self.backend == "postgres":
            leads_ddl = """
                CREATE TABLE IF NOT EXISTS leads (
                    id SERIAL PRIMARY KEY,
                    lead_id TEXT NOT NULL UNIQUE,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    interested_course TEXT NOT NULL,
                    experience_level TEXT NOT NULL,
                    message TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'New',
                    email_status TEXT NOT NULL DEFAULT 'pending',
                    student_email_status TEXT NOT NULL DEFAULT 'pending',
                    admin_email_status TEXT NOT NULL DEFAULT 'pending',
                    email_error TEXT NOT NULL DEFAULT '',
                    consent_given BOOLEAN NOT NULL DEFAULT TRUE,
                    consent_timestamp TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """
            chat_ddl = """
                CREATE TABLE IF NOT EXISTS chat_logs (
                    id SERIAL PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    user_query TEXT NOT NULL,
                    assistant_reply TEXT NOT NULL,
                    model_used TEXT NOT NULL,
                    consent_given BOOLEAN NOT NULL DEFAULT TRUE,
                    created_at TEXT NOT NULL
                )
            """
        else:
            leads_ddl = """
                CREATE TABLE IF NOT EXISTS leads (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    lead_id TEXT NOT NULL UNIQUE,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    interested_course TEXT NOT NULL,
                    experience_level TEXT NOT NULL,
                    message TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'New',
                    email_status TEXT NOT NULL DEFAULT 'pending',
                    student_email_status TEXT NOT NULL DEFAULT 'pending',
                    admin_email_status TEXT NOT NULL DEFAULT 'pending',
                    email_error TEXT NOT NULL DEFAULT '',
                    consent_given INTEGER NOT NULL DEFAULT 1,
                    consent_timestamp TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """
            chat_ddl = """
                CREATE TABLE IF NOT EXISTS chat_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    user_query TEXT NOT NULL,
                    assistant_reply TEXT NOT NULL,
                    model_used TEXT NOT NULL,
                    consent_given INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                )
            """

        with self._connection() as conn:
            self._execute(conn, leads_ddl)
            self._execute(conn, chat_ddl)
            self._migrate_leads_columns(conn)
            self._execute(
                conn,
                "CREATE INDEX IF NOT EXISTS idx_leads_created_at ON leads (created_at DESC)",
            )
            self._execute(
                conn,
                "CREATE INDEX IF NOT EXISTS idx_leads_email ON leads (email)",
            )

    def _get_leads_columns(self, conn: Any) -> set[str]:
        """Return existing column names on the `leads` table without altering data."""
        if self.backend == "postgres":
            cur = self._execute(
                conn,
                "SELECT column_name FROM information_schema.columns WHERE table_name = 'leads'",
            )
            return {dict(r)["column_name"] for r in cur.fetchall()}

        cur = self._execute(conn, "PRAGMA table_info(leads)")
        return {dict(r)["name"] for r in cur.fetchall()}

    def _migrate_leads_columns(self, conn: Any) -> None:
        """Safely add student/admin email status columns to existing databases."""
        existing = self._get_leads_columns(conn)

        if "student_email_status" not in existing:
            self._execute(
                conn,
                "ALTER TABLE leads ADD COLUMN student_email_status TEXT NOT NULL DEFAULT 'pending'",
            )
            self._execute(
                conn,
                "UPDATE leads SET student_email_status = CASE "
                "WHEN email_status = 'not_configured' THEN 'not_configured' "
                "ELSE 'pending' END",
            )

        if "admin_email_status" not in existing:
            self._execute(
                conn,
                "ALTER TABLE leads ADD COLUMN admin_email_status TEXT NOT NULL DEFAULT 'pending'",
            )
            self._execute(
                conn,
                "UPDATE leads SET admin_email_status = email_status",
            )

    def health_check(self) -> tuple[bool, str]:
        """Verify active database connectivity with a lightweight query."""
        try:
            with self._connection() as conn:
                cur = self._execute(conn, "SELECT 1 AS ok")
                cur.fetchone()
            return True, f"Connected to {self.backend_label}"
        except Exception as exc:
            return False, f"Database connection failed: {exc}"

    # ------------------------------------------------------------------
    # Lead CRUD Operations
    # ------------------------------------------------------------------

    def create_lead(
        self,
        *,
        lead_id: str,
        full_name: str,
        email: str,
        phone: str,
        interested_course: str,
        experience_level: str,
        message: str,
        consent_given: bool,
        email_status: str = "pending",
        student_email_status: str = "pending",
        admin_email_status: str = "pending",
        email_error: str = "",
        status: str = "New",
    ) -> dict[str, Any]:
        """Insert a new validated lead record and return the stored row."""
        now = utc_now_iso()
        consent_val: Any = bool(consent_given) if self.backend == "postgres" else int(bool(consent_given))

        sql = """
            INSERT INTO leads (
                lead_id, full_name, email, phone, interested_course,
                experience_level, message, status, email_status,
                student_email_status, admin_email_status, email_error,
                consent_given, consent_timestamp, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        params = (
            lead_id,
            full_name,
            email,
            phone,
            interested_course,
            experience_level,
            message,
            status,
            email_status,
            student_email_status,
            admin_email_status,
            email_error,
            consent_val,
            now,
            now,
            now,
        )
        with self._connection() as conn:
            self._execute(conn, sql, params)

        created = self.get_lead_by_id(lead_id)
        if created is None:
            raise RuntimeError("Lead insertion succeeded but record could not be retrieved.")
        return created

    def get_lead_by_id(self, lead_id: str) -> dict[str, Any] | None:
        """Fetch a single lead by its unique public `lead_id`."""
        with self._connection() as conn:
            cur = self._execute(conn, "SELECT * FROM leads WHERE lead_id = ?", (lead_id,))
            row = cur.fetchone()
            return _normalize_row(dict(row)) if row else None

    def list_leads(self, search_query: str = "") -> list[dict[str, Any]]:
        """Retrieve leads ordered newest-first, optionally filtered by keyword."""
        query_text = search_query.strip()
        if query_text:
            like = f"%{query_text}%"
            sql = """
                SELECT * FROM leads
                WHERE LOWER(lead_id) LIKE LOWER(?)
                   OR LOWER(full_name) LIKE LOWER(?)
                   OR LOWER(email) LIKE LOWER(?)
                   OR LOWER(interested_course) LIKE LOWER(?)
                   OR LOWER(message) LIKE LOWER(?)
                ORDER BY created_at DESC, id DESC
            """
            params: tuple[Any, ...] = (like, like, like, like, like)
        else:
            sql = "SELECT * FROM leads ORDER BY created_at DESC, id DESC"
            params = ()

        with self._connection() as conn:
            cur = self._execute(conn, sql, params)
            rows = cur.fetchall()
            return [_normalize_row(dict(r)) for r in rows]

    def update_lead_status(self, lead_id: str, new_status: str) -> bool:
        """Update workflow status (`New`, `Contacted`, `Qualified`, `Enrolled`, `Archived`)."""
        if new_status not in LEAD_STATUSES:
            raise ValueError(f"Invalid lead status: {new_status}")
        now = utc_now_iso()
        with self._connection() as conn:
            cur = self._execute(
                conn,
                "UPDATE leads SET status = ?, updated_at = ? WHERE lead_id = ?",
                (new_status, now, lead_id),
            )
            return cur.rowcount > 0

    def update_lead_email_status(
        self,
        lead_id: str,
        email_status: str,
        email_error: str = "",
        student_email_status: str | None = None,
        admin_email_status: str | None = None,
    ) -> bool:
        """Record SMTP notification outcomes without altering lead details."""
        now = utc_now_iso()
        student_status = student_email_status or email_status
        admin_status = admin_email_status or email_status
        with self._connection() as conn:
            cur = self._execute(
                conn,
                """
                UPDATE leads
                SET email_status = ?,
                    student_email_status = ?,
                    admin_email_status = ?,
                    email_error = ?,
                    updated_at = ?
                WHERE lead_id = ?
                """,
                (email_status, student_status, admin_status, email_error[:500], now, lead_id),
            )
            return cur.rowcount > 0

    def delete_lead(self, lead_id: str) -> bool:
        """Permanently delete a lead record (supports user privacy erasure requests)."""
        with self._connection() as conn:
            cur = self._execute(conn, "DELETE FROM leads WHERE lead_id = ?", (lead_id,))
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Opt-in Anonymized Chatbot Activity Logs
    # ------------------------------------------------------------------

    def log_chat_interaction(
        self,
        *,
        session_id: str,
        user_query: str,
        assistant_reply: str,
        model_used: str,
        consent_given: bool,
    ) -> bool:
        """Persist a chat turn ONLY when the user explicitly opted in."""
        if not consent_given:
            return False

        now = utc_now_iso()
        consent_val: Any = True if self.backend == "postgres" else 1
        sql = """
            INSERT INTO chat_logs (
                session_id, user_query, assistant_reply, model_used, consent_given, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """
        with self._connection() as conn:
            self._execute(
                conn,
                sql,
                (session_id, user_query, assistant_reply, model_used, consent_val, now),
            )
        return True

    def count_chat_logs(self) -> int:
        """Return count of consent-approved anonymized chat interactions."""
        with self._connection() as conn:
            cur = self._execute(conn, "SELECT COUNT(*) AS total FROM chat_logs")
            row = cur.fetchone()
            if row is None:
                return 0
            return int(dict(row)["total"])
