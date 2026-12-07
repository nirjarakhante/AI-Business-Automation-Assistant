"""Streamlit AppTest integration tests covering navigation, registration, email, and Admin Dashboard."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from src.auth import hash_password
from src.config import INQUIRY_OPTIONS
from src.database import DatabaseRepository


def test_app_registration_to_database_to_admin_dashboard_workflow(
    tmp_path: Path, monkeypatch
) -> None:
    db_file = tmp_path / "ui_test.db"
    monkeypatch.setenv("DB_BACKEND", "sqlite")
    monkeypatch.setenv("SQLITE_PATH", str(db_file))
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "sender@gmail.com")
    monkeypatch.setenv("SMTP_PASSWORD", "test_app_password")
    monkeypatch.setenv("ADMIN_EMAIL", "admin@gmail.com")
    monkeypatch.setenv("ADMIN_PASSWORD_HASH", hash_password("UiTestAdmin!2026"))

    app_path = Path(__file__).resolve().parent.parent / "app.py"

    with patch("src.email_service.smtplib.SMTP") as mock_smtp:
        at = AppTest.from_file(app_path, default_timeout=15)
        at.run()
        assert not at.exception

        # Click Home Hero CTA "Start Chatting" -> navigates to AI Chatbot
        at.main.button[0].click().run()
        assert not at.exception
        assert any("GROQ_API_KEY" in w.value for w in at.warning)

        # Navigate to Lead Registration via sidebar
        at.sidebar.button(key="nav_Lead Registration").click().run()
        assert not at.exception

        at.main.text_input[0].set_value("Aarav Mehta")
        at.main.text_input[1].set_value("+91 98765 43210")
        at.main.text_input[2].set_value("aarav.mehta@example.com")
        at.main.text_area[0].set_value(
            "Interested in the Codenixia AI / LLM / Automation Internship Program."
        )
        at.main.checkbox[0].check()
        at.main.button[0].click().run()  # Submit Registration button
        assert not at.exception
        assert any("Registration Confirmed" in s.value for s in at.success)
        assert any("Student Confirmation Email" in s.value for s in at.success)
        assert any("Admin Notification" in s.value for s in at.success)
        assert mock_smtp.return_value.__enter__.return_value.send_message.call_count == 2

        # Verify record was saved directly to SQLite DB
        repo = DatabaseRepository(backend="sqlite", sqlite_path=str(db_file))
        rows = repo.list_leads()
        assert len(rows) == 1
        assert rows[0]["full_name"] == "Aarav Mehta"
        assert rows[0]["student_email_status"] == "sent"
        assert rows[0]["admin_email_status"] == "sent"

        # Click "View in Admin Dashboard" button on success screen
        at.main.button(key="goto_admin_dashboard_btn").click().run()
        assert not at.exception

        # Unauthenticated visitors must NEVER see any student dataframe
        assert len(at.dataframe) == 0

        # Unlock Admin Dashboard with PBKDF2 password
        at.main.text_input[0].set_value("UiTestAdmin!2026")
        at.main.button[0].click().run()
        assert not at.exception
        assert len(at.dataframe) == 1
        table_df = at.dataframe[0].value
        assert "Aarav Mehta" in table_df["Student Name"].values
        assert "aarav.mehta@example.com" in table_df["Email Address"].values
        assert "Reference ID" in table_df.columns
        assert any("Individual Student Details" in md.value for md in at.markdown)

        # Test search filter in Admin Dashboard
        at.main.text_input[0].set_value("nonexistent_student").run()
        assert len(at.dataframe[0].value) == 0

        at.main.text_input[0].set_value("Aarav").run()
        assert len(at.dataframe[0].value) == 1

        # Test course filter in Admin Dashboard
        at.main.selectbox[0].set_value(INQUIRY_OPTIONS[0]).run()
        assert len(at.dataframe[0].value) == 1
