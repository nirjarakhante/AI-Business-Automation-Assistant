"""End-to-end lead automation workflow tests including student & admin Gmail SMTP."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from src.config import AppSettings, EXPERIENCE_LEVELS, INQUIRY_OPTIONS
from src.database import DatabaseRepository
from src.email_service import STUDENT_EMAIL_SUBJECT, send_lead_notification
from src.lead_manager import process_lead_submission


def _make_settings(
    *,
    smtp_configured: bool = True,
    admin_email: str = "admin@example.com",
    smtp_password: str = "abcd efgh ijkl mnop",
) -> AppSettings:
    return AppSettings(
        groq_api_key="",
        groq_model="llama-3.3-70b-versatile",
        database_url="",
        db_backend="sqlite",
        sqlite_path="",
        admin_password_hash="",
        smtp_host="smtp.gmail.com" if smtp_configured else "",
        smtp_port=587,
        smtp_user="sender@gmail.com" if smtp_configured else "",
        smtp_password=smtp_password if smtp_configured else "",
        admin_email=admin_email if smtp_configured else "",
    )


def test_workflow_sends_student_confirmation_and_admin_email_via_mocked_smtp(
    tmp_path: Path,
) -> None:
    repo = DatabaseRepository(backend="sqlite", sqlite_path=str(tmp_path / "wf.db"))
    repo.init_schema()
    settings = _make_settings(smtp_configured=True)

    with patch("src.email_service.smtplib.SMTP") as mock_smtp:
        result = process_lead_submission(
            full_name="Meera Deshmukh",
            email="meera@example.com",
            phone="+91 98230 11223",
            interested_course=INQUIRY_OPTIONS[0],
            experience_level=EXPERIENCE_LEVELS[1],
            message="Interested in Codenixia AI internship details.",
            consent_given=True,
            repository=repo,
            settings=settings,
            email_sender=send_lead_notification,
        )

    assert result.success is True
    assert result.lead_id is not None and result.lead_id.startswith("LD-")
    assert result.email_result is not None
    assert result.email_result.status == "sent"
    assert result.email_result.student_status == "sent"
    assert result.email_result.admin_status == "sent"

    smtp_instance = mock_smtp.return_value.__enter__.return_value
    smtp_instance.starttls.assert_called_once()
    smtp_instance.login.assert_called_once_with("sender@gmail.com", "abcdefghijklmnop")
    assert smtp_instance.send_message.call_count == 2

    student_msg = smtp_instance.send_message.call_args_list[0].args[0]
    admin_msg = smtp_instance.send_message.call_args_list[1].args[0]

    assert student_msg["To"] == "meera@example.com"
    assert student_msg["Subject"] == STUDENT_EMAIL_SUBJECT
    student_html = student_msg.get_body(preferencelist=("html",)).get_content()
    assert "Meera Deshmukh" in student_html
    assert INQUIRY_OPTIONS[0] in student_html
    assert result.lead_id in student_html

    assert admin_msg["To"] == "admin@example.com"
    assert "Meera Deshmukh" in admin_msg["Subject"]

    stored = repo.get_lead_by_id(result.lead_id)
    assert stored is not None
    assert stored["email_status"] == "sent"
    assert stored["student_email_status"] == "sent"
    assert stored["admin_email_status"] == "sent"


def test_student_email_still_sends_when_admin_email_is_unset(tmp_path: Path) -> None:
    repo = DatabaseRepository(backend="sqlite", sqlite_path=str(tmp_path / "wf_partial.db"))
    repo.init_schema()
    settings = _make_settings(smtp_configured=True, admin_email="")

    with patch("src.email_service.smtplib.SMTP") as mock_smtp:
        result = process_lead_submission(
            full_name="Sanya Kapoor",
            email="sanya@example.com",
            phone="9876543210",
            interested_course=INQUIRY_OPTIONS[0],
            experience_level=EXPERIENCE_LEVELS[0],
            message="Looking to join the AI internship program.",
            consent_given=True,
            repository=repo,
            settings=settings,
            email_sender=send_lead_notification,
        )

    assert result.success is True
    assert result.email_result is not None
    assert result.email_result.status == "partial"
    assert result.email_result.student_status == "sent"
    assert result.email_result.admin_status == "not_configured"
    assert mock_smtp.return_value.__enter__.return_value.send_message.call_count == 1


def test_smtp_failure_preserves_lead_and_redacts_password(tmp_path: Path) -> None:
    repo = DatabaseRepository(backend="sqlite", sqlite_path=str(tmp_path / "wf_fail.db"))
    repo.init_schema()
    secret_pw = "super_secret_app_pw"
    settings = _make_settings(smtp_configured=True, smtp_password=secret_pw)

    with patch(
        "src.email_service.smtplib.SMTP",
        side_effect=OSError(f"Auth failed for {secret_pw}"),
    ):
        result = process_lead_submission(
            full_name="Kabir Joshi",
            email="kabir@example.com",
            phone="9876501234",
            interested_course=INQUIRY_OPTIONS[1],
            experience_level=EXPERIENCE_LEVELS[2],
            message="Need information on business automation workflows.",
            consent_given=True,
            repository=repo,
            settings=settings,
            email_sender=send_lead_notification,
        )

    # Lead MUST be persisted despite SMTP failure, with honest failed status and redacted error
    assert result.success is True
    assert result.lead_id is not None
    assert result.email_result is not None
    assert result.email_result.status == "failed"
    assert result.email_result.student_status == "failed"
    assert result.email_result.admin_status == "failed"
    assert secret_pw not in result.email_result.error_detail
    assert "[REDACTED]" in result.email_result.error_detail

    stored = repo.get_lead_by_id(result.lead_id)
    assert stored is not None
    assert stored["full_name"] == "Kabir Joshi"
    assert stored["email_status"] == "failed"
    assert stored["student_email_status"] == "failed"
    assert secret_pw not in stored["email_error"]


def test_unconfigured_smtp_returns_honest_not_configured_status(tmp_path: Path) -> None:
    repo = DatabaseRepository(backend="sqlite", sqlite_path=str(tmp_path / "wf_nocfg.db"))
    repo.init_schema()
    settings = _make_settings(smtp_configured=False)

    result = process_lead_submission(
        full_name="Ananya Rao",
        email="ananya@example.com",
        phone="9123456789",
        interested_course=INQUIRY_OPTIONS[0],
        experience_level=EXPERIENCE_LEVELS[0],
        message="Please share details on Round 1 assessment.",
        consent_given=True,
        repository=repo,
        settings=settings,
        email_sender=send_lead_notification,
    )

    assert result.success is True
    assert result.email_result is not None
    assert result.email_result.status == "not_configured"
    assert result.email_result.student_status == "not_configured"
    assert result.email_result.admin_status == "not_configured"
    assert repo.get_lead_by_id(result.lead_id) is not None


def test_missing_consent_blocks_database_insertion(tmp_path: Path) -> None:
    repo = DatabaseRepository(backend="sqlite", sqlite_path=str(tmp_path / "wf_noconsent.db"))
    repo.init_schema()
    settings = _make_settings(smtp_configured=False)

    result = process_lead_submission(
        full_name="Ananya Rao",
        email="ananya@example.com",
        phone="9123456789",
        interested_course=INQUIRY_OPTIONS[0],
        experience_level=EXPERIENCE_LEVELS[0],
        message="Please share details on Round 1 assessment.",
        consent_given=False,
        repository=repo,
        settings=settings,
    )

    assert result.success is False
    assert result.lead_id is None
    assert repo.list_leads() == []


def test_resend_and_sendgrid_transactional_providers_and_redaction(tmp_path: Path) -> None:
    from types import SimpleNamespace

    repo = DatabaseRepository(backend="sqlite", sqlite_path=str(tmp_path / "providers.db"))
    repo.init_schema()

    resend_settings = AppSettings(
        groq_api_key="",
        groq_model="llama-3.3-70b-versatile",
        database_url="",
        db_backend="sqlite",
        sqlite_path="",
        admin_password_hash="",
        smtp_host="",
        smtp_port=587,
        smtp_user="",
        smtp_password="",
        admin_email="admin@codenixia-demo.com",
        email_provider="resend",
        resend_api_key="re_secret_test_token_123",
        email_from="Codenixia <noreply@codenixia-demo.com>",
    )

    with patch(
        "src.email_service.requests.post",
        return_value=SimpleNamespace(status_code=200, text='{"id":"em_1"}'),
    ) as mock_post:
        res = process_lead_submission(
            full_name="Student One",
            email="student1@example.com",
            phone="9876543210",
            interested_course=INQUIRY_OPTIONS[0],
            experience_level=EXPERIENCE_LEVELS[0],
            message="Testing Resend transactional email.",
            consent_given=True,
            repository=repo,
            settings=resend_settings,
        )
    assert res.success is True
    assert res.email_result is not None
    assert res.email_result.provider == "resend"
    assert res.email_result.student_status == "sent"
    assert res.email_result.admin_status == "sent"
    assert mock_post.call_count == 2

    # SendGrid error must preserve lead and redact SENDGRID_API_KEY
    sg_key = "SG.secret_sendgrid_key_999"
    sg_settings = AppSettings(
        groq_api_key="",
        groq_model="llama-3.3-70b-versatile",
        database_url="",
        db_backend="sqlite",
        sqlite_path="",
        admin_password_hash="",
        smtp_host="",
        smtp_port=587,
        smtp_user="",
        smtp_password="",
        admin_email="admin@codenixia-demo.com",
        email_provider="sendgrid",
        sendgrid_api_key=sg_key,
        email_from="noreply@codenixia-demo.com",
    )

    with patch(
        "src.email_service.requests.post",
        side_effect=RuntimeError(f"Unauthorized with key {sg_key}"),
    ):
        res2 = process_lead_submission(
            full_name="Student Two",
            email="student2@example.com",
            phone="9876500000",
            interested_course=INQUIRY_OPTIONS[1],
            experience_level=EXPERIENCE_LEVELS[1],
            message="Testing multi-user registration without overwrite.",
            consent_given=True,
            repository=repo,
            settings=sg_settings,
        )

    assert res2.success is True
    assert res2.lead_id != res.lead_id
    assert res2.email_result is not None
    assert res2.email_result.status == "failed"
    assert sg_key not in res2.email_result.error_detail
    assert "[REDACTED]" in res2.email_result.error_detail

    # Both students remain saved independently in the database
    all_rows = repo.list_leads()
    assert len(all_rows) == 2
    assert {r["email"] for r in all_rows} == {"student1@example.com", "student2@example.com"}
