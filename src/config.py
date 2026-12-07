"""Application configuration, secrets resolution, theme palette, and knowledge base.

Reads secrets strictly from environment variables (`.env`) or `st.secrets`
without ever hardcoding credentials in source code.

Knowledge Base Policy:
- `VERIFIED_ORG_INFO` strictly reflects facts directly stated in the
  Codenixia Round-1 Practical Assessment PDF.
- `INQUIRY_TRACK_CATALOG` clearly marks placeholder inquiry tracks and avoids
  fabricating unverified course fees, durations, schedules, or career outcomes.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from dotenv import dotenv_values, load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE_PATH = PROJECT_ROOT / ".env"
SECRETS_TOML_PATH = PROJECT_ROOT / ".streamlit" / "secrets.toml"

_PLACEHOLDER_MARKERS = (
    "your_groq_api_key_here",
    "your_sender_email",
    "your_sender_email@gmail.com",
    "your_16_char_app_password",
    "admin_recipient@example.com",
    "your_resend_api_key_here",
    "your_sendgrid_api_key_here",
    "noreply@yourdomain.com",
    "replace_salt",
    "replace_hash",
)


def is_placeholder_secret(value: str) -> bool:
    """Return True only for known template placeholders, not real API keys."""
    cleaned = (value or "").strip()
    if not cleaned:
        return False
    lowered = cleaned.lower()
    if lowered in _PLACEHOLDER_MARKERS:
        return True
    return lowered.startswith("your_") or "placeholder" in lowered


def _refresh_dotenv() -> None:
    """Reload `.env` from PROJECT_ROOT outside pytest so edits take effect immediately."""
    if os.getenv("PYTEST_CURRENT_TEST"):
        return
    if ENV_FILE_PATH.exists():
        load_dotenv(ENV_FILE_PATH, override=True)


_refresh_dotenv()

# --- Strict SaaS Color Theme Tokens (White + Sky Blue + Light Blue) ---
THEME = {
    "primary": "#38BDF8",
    "secondary": "#E0F2FE",
    "background": "#FFFFFF",
    "page_background": "#F5FAFF",
    "dark_text": "#0F172A",
    "muted_text": "#475569",
    "accent": "#2563EB",
    "border": "#DBEAFE",
    "success": "#059669",
    "warning": "#D97706",
    "error": "#DC2626",
}

# --- Verified Information (Directly from Assessment PDF) ---
VERIFIED_ORG_INFO: dict[str, Any] = {
    "organization": "Codenixia",
    "location": "Pune, India",
    "website": "https://www.codenixia.com",
    "verified_program": "Codenixia AI / LLM / Automation Internship Program",
    "assessment_title": "AI-Powered Business Automation Assistant (Round-1 Practical Assessment)",
    "core_competencies": [
        "AI / LLM Integration & Intelligent Response Generation",
        "Automated Business Workflows (Lead Capture, Storage & Notifications)",
        "Persistent Cloud Data Storage & Analytics Dashboards",
        "Modular Python System Design & Public Cloud Deployment",
    ],
}

# --- Clearly Separated Inquiry Categories / Placeholders ---
# IMPORTANT: Do NOT invent commercial fees, batch dates, durations, or placement claims.
INQUIRY_TRACK_CATALOG: list[dict[str, str]] = [
    {
        "title": "Codenixia AI / LLM / Automation Internship Program",
        "badge": "Verified Program (Assessment PDF)",
        "is_placeholder": "false",
        "summary": (
            "Practical internship program focused on AI/LLM integration, "
            "automation workflows, backend system design, data storage, and live deployment."
        ),
        "details_note": "Official batch dates, selection steps & terms: Confirmed by Codenixia team.",
    },
    {
        "title": "AI Assistant & Chatbot Integration Inquiry [Placeholder]",
        "badge": "Placeholder Inquiry Track",
        "is_placeholder": "true",
        "summary": (
            "Sample business inquiry category for custom LLM chatbots and knowledge-grounded "
            "customer support assistants. Replace with official Codenixia service specs."
        ),
        "details_note": "Scope, timeline & pricing: Placeholder — confirmed after advisor consultation.",
    },
    {
        "title": "Business Process & Lead Automation Inquiry [Placeholder]",
        "badge": "Placeholder Inquiry Track",
        "is_placeholder": "true",
        "summary": (
            "Sample business inquiry category for automated lead capture, cloud database "
            "pipelines, email alerts, and analytics dashboards."
        ),
        "details_note": "Scope, timeline & pricing: Placeholder — confirmed after advisor consultation.",
    },
    {
        "title": "General Program / Partnership Inquiry",
        "badge": "General Inquiry",
        "is_placeholder": "false",
        "summary": (
            "Ask about program eligibility, application process, or custom business "
            "automation collaborations with Codenixia."
        ),
        "details_note": "Response handled directly by the Codenixia team.",
    },
]

INQUIRY_OPTIONS: list[str] = [item["title"] for item in INQUIRY_TRACK_CATALOG]

EXPERIENCE_LEVELS: list[str] = [
    "Student / Fresher",
    "0–2 Years (Early Career)",
    "2–5 Years (Intermediate)",
    "5+ Years (Experienced / Business Owner)",
]

LEAD_STATUSES: list[str] = ["New", "Contacted", "Qualified", "Enrolled", "Archived"]

SUGGESTED_QUESTIONS: list[str] = [
    "What is the Codenixia AI / LLM / Automation Internship Program?",
    "What technical modules are evaluated in the Round-1 assessment?",
    "How does this AI Business Automation Assistant workflow work?",
    "Where can I confirm official fees, schedules, or batch timelines?",
]


def _read_secret_with_source(key: str, default: str = "") -> tuple[str, str]:
    """Read configuration from environment / `.env` first, then Streamlit secrets."""
    env_val = os.getenv(key)
    if env_val is not None and env_val.strip() != "":
        source = (
            "dotenv"
            if (ENV_FILE_PATH.exists() and key in dotenv_values(ENV_FILE_PATH))
            else "process_env"
        )
        return env_val.strip().strip('"').strip("'"), source

    try:
        import streamlit as st

        if SECRETS_TOML_PATH.exists() or os.getenv("STREAMLIT_SHARING_MODE") or len(st.secrets) > 0:
            if key in st.secrets:
                secret_val = st.secrets[key]
                return str(secret_val).strip(), "st_secrets"
    except Exception:
        pass

    return default, "unset"


def _read_secret(key: str, default: str = "") -> str:
    """Read configuration from environment variables first, then Streamlit secrets."""
    value, _ = _read_secret_with_source(key, default)
    return value


@dataclass(frozen=True)
class AppSettings:
    """Runtime settings resolved externally from environment or Streamlit secrets."""

    groq_api_key: str
    groq_model: str
    database_url: str
    db_backend: str
    sqlite_path: str
    admin_password_hash: str
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    admin_email: str
    email_provider: str = "auto"
    resend_api_key: str = ""
    sendgrid_api_key: str = ""
    email_from: str = ""

    @property
    def active_db_backend(self) -> str:
        """Resolve whether Supabase PostgreSQL or local SQLite should be used."""
        requested = self.db_backend.lower()
        if requested == "sqlite":
            return "sqlite"
        if requested == "postgres":
            return "postgres"
        return "postgres" if self.database_url and not is_placeholder_secret(self.database_url) else "sqlite"

    @property
    def effective_sender_address(self) -> str:
        """Return verified transactional sender address (`EMAIL_FROM` or fallback `SMTP_USER`)."""
        if self.email_from and not is_placeholder_secret(self.email_from):
            return self.email_from.strip()
        if self.smtp_user and not is_placeholder_secret(self.smtp_user):
            return self.smtp_user.strip()
        return ""

    @property
    def resend_configured(self) -> bool:
        """Return True when Resend API key and verified sender address are set."""
        return (
            bool(self.resend_api_key)
            and not is_placeholder_secret(self.resend_api_key)
            and bool(self.effective_sender_address)
        )

    @property
    def sendgrid_configured(self) -> bool:
        """Return True when SendGrid API key and verified sender address are set."""
        return (
            bool(self.sendgrid_api_key)
            and not is_placeholder_secret(self.sendgrid_api_key)
            and bool(self.effective_sender_address)
        )

    @property
    def student_smtp_configured(self) -> bool:
        """Return True when SMTP host, port, user, and password are configured."""
        return all(
            [
                bool(self.smtp_host),
                self.smtp_port > 0,
                bool(self.smtp_user) and not is_placeholder_secret(self.smtp_user),
                bool(self.smtp_password) and not is_placeholder_secret(self.smtp_password),
            ]
        )

    @property
    def admin_email_configured(self) -> bool:
        """Return True when an active email transport and non-placeholder ADMIN_EMAIL are set."""
        return (
            self.active_email_provider != "none"
            and bool(self.admin_email)
            and not is_placeholder_secret(self.admin_email)
        )

    @property
    def active_email_provider(self) -> str:
        """Resolve active email transport (`resend`, `sendgrid`, `smtp`, or `none`)."""
        pref = (self.email_provider or "auto").strip().lower()
        if pref == "resend":
            return "resend" if self.resend_configured else "none"
        if pref == "sendgrid":
            return "sendgrid" if self.sendgrid_configured else "none"
        if pref == "smtp":
            return "smtp" if self.student_smtp_configured else "none"

        if self.resend_configured:
            return "resend"
        if self.sendgrid_configured:
            return "sendgrid"
        if self.student_smtp_configured:
            return "smtp"
        return "none"

    @property
    def smtp_configured(self) -> bool:
        """Return True when full email delivery (student + admin) is configured."""
        return self.active_email_provider != "none" and self.admin_email_configured

    @property
    def groq_configured(self) -> bool:
        """Return True when a real (non-empty, non-placeholder) Groq API key is available."""
        return bool(self.groq_api_key) and not is_placeholder_secret(self.groq_api_key)

    @property
    def admin_auth_configured(self) -> bool:
        """Return True when a PBKDF2 admin password hash is configured."""
        return bool(self.admin_password_hash) and not is_placeholder_secret(self.admin_password_hash)


def load_settings() -> AppSettings:
    """Load fresh application settings from `.env`, environment, or Streamlit secrets."""
    _refresh_dotenv()

    raw_port = _read_secret("SMTP_PORT", "587")
    try:
        smtp_port = int(raw_port)
    except ValueError:
        smtp_port = 587

    default_sqlite = str(PROJECT_ROOT / "data" / "leads.db")
    return AppSettings(
        groq_api_key=_read_secret("GROQ_API_KEY"),
        groq_model=_read_secret("GROQ_MODEL", "llama-3.3-70b-versatile"),
        database_url=_read_secret("DATABASE_URL"),
        db_backend=_read_secret("DB_BACKEND", "auto"),
        sqlite_path=_read_secret("SQLITE_PATH", default_sqlite),
        admin_password_hash=_read_secret("ADMIN_PASSWORD_HASH"),
        smtp_host=_read_secret("SMTP_HOST"),
        smtp_port=smtp_port,
        smtp_user=_read_secret("SMTP_USER"),
        smtp_password=_read_secret("SMTP_PASSWORD"),
        admin_email=_read_secret("ADMIN_EMAIL"),
        email_provider=_read_secret("EMAIL_PROVIDER", "auto"),
        resend_api_key=_read_secret("RESEND_API_KEY"),
        sendgrid_api_key=_read_secret("SENDGRID_API_KEY"),
        email_from=_read_secret("EMAIL_FROM"),
    )


def diagnose_groq_config() -> dict[str, Any]:
    """Return a safe, key-redacting diagnostic summary for Groq configuration."""
    _refresh_dotenv()
    key_val, active_source = _read_secret_with_source("GROQ_API_KEY")
    model_val, _ = _read_secret_with_source("GROQ_MODEL", "llama-3.3-70b-versatile")
    is_placeholder = is_placeholder_secret(key_val)

    if not key_val:
        key_format = "empty"
    elif is_placeholder:
        key_format = "placeholder"
    elif key_val.startswith("gsk_"):
        key_format = "groq_key"
    else:
        key_format = "custom_key"

    return {
        "env_file_path": str(ENV_FILE_PATH),
        "env_file_exists": ENV_FILE_PATH.exists(),
        "secrets_toml_exists": SECRETS_TOML_PATH.exists(),
        "active_source": active_source,
        "key_configured": bool(key_val) and not is_placeholder,
        "is_placeholder": is_placeholder,
        "key_length": len(key_val),
        "key_format": key_format,
        "model": model_val,
    }


def diagnose_email_config() -> dict[str, Any]:
    """Return a safe, credential-redacting diagnostic summary for email delivery."""
    settings = load_settings()
    return {
        "env_file_path": str(ENV_FILE_PATH),
        "active_provider": settings.active_email_provider,
        "email_from_configured": bool(settings.effective_sender_address),
        "resend_configured": settings.resend_configured,
        "sendgrid_configured": settings.sendgrid_configured,
        "smtp_host": settings.smtp_host or "(unset)",
        "smtp_port": settings.smtp_port,
        "smtp_user_configured": bool(settings.smtp_user) and not is_placeholder_secret(settings.smtp_user),
        "smtp_password_configured": bool(settings.smtp_password) and not is_placeholder_secret(settings.smtp_password),
        "student_smtp_configured": settings.student_smtp_configured,
        "admin_email_configured": settings.admin_email_configured,
    }


def diagnose_smtp_config() -> dict[str, Any]:
    """Backward-compatible alias for email configuration diagnostics."""
    return diagnose_email_config()


def diagnose_database_config() -> dict[str, Any]:
    """Return a safe, password-redacting diagnostic summary for database persistence."""
    settings = load_settings()
    db_host = ""
    ssl_enforced = False
    if settings.database_url and not is_placeholder_secret(settings.database_url):
        parsed = urlparse(settings.database_url)
        db_host = parsed.hostname or ""
        ssl_enforced = "sslmode=require" in settings.database_url or "sslmode=verify" in settings.database_url

    return {
        "active_backend": settings.active_db_backend,
        "requested_backend": settings.db_backend,
        "database_url_configured": bool(settings.database_url) and not is_placeholder_secret(settings.database_url),
        "postgres_host": db_host,
        "ssl_enforced": ssl_enforced,
        "sqlite_path": str(Path(settings.sqlite_path).resolve()),
        "production_ready": settings.active_db_backend == "postgres",
    }


def build_knowledge_base_prompt() -> str:
    """Build the system instruction grounding the assistant in verified info vs placeholders."""
    competencies = "\n".join(
        f"- {item}" for item in VERIFIED_ORG_INFO["core_competencies"]
    )
    tracks = "\n".join(
        f"- {item['title']} ({item['badge']}): {item['summary']} [{item['details_note']}]"
        for item in INQUIRY_TRACK_CATALOG
    )

    return f"""You are the official AI Business Automation Assistant for {VERIFIED_ORG_INFO['organization']} ({VERIFIED_ORG_INFO['location']}, {VERIFIED_ORG_INFO['website']}).

Your role is to answer visitor questions about {VERIFIED_ORG_INFO['organization']}, the {VERIFIED_ORG_INFO['verified_program']}, and business automation inquiries clearly, accurately, and professionally.

VERIFIED INFORMATION (from official assessment brief):
- Organization: {VERIFIED_ORG_INFO['organization']}
- Location: {VERIFIED_ORG_INFO['location']}
- Website: {VERIFIED_ORG_INFO['website']}
- Program: {VERIFIED_ORG_INFO['verified_program']}
- Key Focus Areas:
{competencies}

INQUIRY TRACKS & CLEARLY LABELED PLACEHOLDERS:
{tracks}

STRICT GROUNDING & HONESTY RULES:
1. NEVER invent, guess, or fabricate course fees, tuition prices, batch dates, durations, class timings, stipends, or guaranteed career/placement outcomes.
2. If a user asks for fees, schedules, exact durations, or placement guarantees, clearly state that those official details are not listed in the assistant's verified knowledge base and must be confirmed directly by the Codenixia team—then invite them to submit an inquiry on the **Lead Registration** page.
3. Clearly distinguish verified program information from placeholder business inquiry categories whenever relevant.
4. Do NOT ask users to paste sensitive personal data (passwords, payment info, government IDs) into the chat.
5. Keep responses concise, structured, friendly, and actionable.
"""
