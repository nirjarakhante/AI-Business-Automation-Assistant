"""Transactional email notification service for students and admins.

Supports three production-grade transports configured via `.env` / `st.secrets`:
1. Resend HTTPS API (`EMAIL_PROVIDER=resend` or `auto` with `RESEND_API_KEY` + `EMAIL_FROM`)
2. SendGrid HTTPS API (`EMAIL_PROVIDER=sendgrid` or `auto` with `SENDGRID_API_KEY` + `EMAIL_FROM`)
3. SMTP STARTTLS (`EMAIL_PROVIDER=smtp` or `auto` with `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`)

Failures are caught, sanitized (never exposing API keys or SMTP passwords),
and returned honestly via `EmailResult` so database registrations are never lost.
"""

from __future__ import annotations

import smtplib
from dataclasses import dataclass
from email.message import EmailMessage

import requests

from src.config import AppSettings
from src.validation import ValidatedLead, escape_for_html

STUDENT_EMAIL_SUBJECT = "Thank You for Joining Our Course!"
RESEND_API_URL = "https://api.resend.com/emails"
SENDGRID_API_URL = "https://api.sendgrid.com/v3/mail/send"


@dataclass(frozen=True)
class EmailResult:
    """Honest outcome of attempting student confirmation and admin notification emails."""

    status: str  # "sent" | "partial" | "not_configured" | "failed"
    summary: str
    error_detail: str = ""
    student_status: str = "not_configured"  # "sent" | "not_configured" | "failed"
    admin_status: str = "not_configured"    # "sent" | "not_configured" | "failed"
    student_summary: str = ""
    admin_summary: str = ""
    provider: str = "none"


def _sanitize_email_error(exc: Exception | str, settings: AppSettings) -> str:
    """Remove any accidental API key or SMTP credential echo from error text."""
    raw = str(exc)
    for secret in (
        settings.smtp_password,
        settings.smtp_password.replace(" ", ""),
        settings.smtp_user,
        settings.resend_api_key,
        settings.sendgrid_api_key,
    ):
        if secret:
            raw = raw.replace(secret, "[REDACTED]")
    if isinstance(exc, Exception):
        return f"{type(exc).__name__}: {raw[:300]}"
    return raw[:300]


def _normalize_smtp_password(settings: AppSettings) -> str:
    """Strip display spaces from 16-char Gmail App Passwords when targeting Gmail SMTP."""
    if settings.smtp_host.strip().lower() == "smtp.gmail.com":
        return settings.smtp_password.replace(" ", "")
    return settings.smtp_password


def _student_bodies(
    *, lead_id: str, lead: ValidatedLead, created_at: str
) -> tuple[str, str]:
    """Return (plain_text, html) for the student confirmation email."""
    plain_body = (
        f"Hello {lead.full_name},\n\n"
        f"Thank you for joining our course! Your registration has been confirmed.\n\n"
        f"Registration Summary:\n"
        f"- Student Name:      {lead.full_name}\n"
        f"- Selected Course:   {lead.interested_course}\n"
        f"- Lead Reference ID: {lead_id}\n"
        f"- Registered At UTC: {created_at}\n\n"
        f"We are excited to welcome you to Codenixia! Our team will review your inquiry "
        f"and follow up with official onboarding details soon.\n\n"
        f"Warm regards,\n"
        f"Codenixia Team | Pune\n"
        f"https://www.codenixia.com\n"
    )
    html_body = f"""\
<!DOCTYPE html>
<html>
<body style="font-family: 'Segoe UI', Arial, sans-serif; background-color: #F5FAFF; padding: 28px 16px; color: #0F172A; margin: 0;">
  <div style="max-width: 620px; margin: 0 auto; background: #FFFFFF; border: 1px solid #DBEAFE; border-radius: 16px; overflow: hidden; box-shadow: 0 8px 24px rgba(37, 99, 235, 0.08);">
    <div style="background: linear-gradient(135deg, #38BDF8 0%, #2563EB 100%); padding: 28px 28px; color: #FFFFFF;">
      <div style="font-size: 12px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; opacity: 0.9; margin-bottom: 6px;">
        Codenixia &middot; Registration Confirmed
      </div>
      <h1 style="margin: 0; font-size: 24px; line-height: 1.25;">Thank You for Joining Our Course!</h1>
    </div>
    <div style="padding: 28px;">
      <p style="font-size: 15px; line-height: 1.6; margin-top: 0;">
        Dear <strong>{escape_for_html(lead.full_name)}</strong>,
      </p>
      <p style="font-size: 15px; line-height: 1.65; color: #334155;">
        Welcome to <strong>Codenixia</strong>! Your course registration has been received and saved successfully.
        We are thrilled to have you take this step toward mastering AI and business automation.
      </p>
      <div style="margin: 22px 0; padding: 18px 20px; background: #F5FAFF; border: 1px solid #DBEAFE; border-left: 4px solid #38BDF8; border-radius: 12px;">
        <div style="font-size: 12px; font-weight: 700; color: #2563EB; letter-spacing: 0.05em; text-transform: uppercase; margin-bottom: 10px;">
          Your Registration Details
        </div>
        <table style="width: 100%; border-collapse: collapse; font-size: 14px;">
          <tr>
            <td style="padding: 6px 0; color: #475569; width: 165px;"><strong>Student Name</strong></td>
            <td style="padding: 6px 0; color: #0F172A;">{escape_for_html(lead.full_name)}</td>
          </tr>
          <tr>
            <td style="padding: 6px 0; color: #475569;"><strong>Selected Course</strong></td>
            <td style="padding: 6px 0; color: #0F172A;"><strong>{escape_for_html(lead.interested_course)}</strong></td>
          </tr>
          <tr>
            <td style="padding: 6px 0; color: #475569;"><strong>Reference ID</strong></td>
            <td style="padding: 6px 0; color: #2563EB; font-weight: 700;">{escape_for_html(lead_id)}</td>
          </tr>
          <tr>
            <td style="padding: 6px 0; color: #475569;"><strong>Registered (UTC)</strong></td>
            <td style="padding: 6px 0; color: #0F172A;">{escape_for_html(created_at)}</td>
          </tr>
        </table>
      </div>
      <p style="font-size: 14px; line-height: 1.65; color: #475569;">
        Please keep your Reference ID (<strong>{escape_for_html(lead_id)}</strong>) handy.
        Our team will connect with you shortly with official onboarding details and next steps.
      </p>
      <p style="font-size: 14px; line-height: 1.6; margin-bottom: 0; color: #0F172A;">
        Warm regards,<br/>
        <strong>Codenixia Team</strong> &middot; Pune<br/>
        <a href="https://www.codenixia.com" style="color: #2563EB; text-decoration: none;">www.codenixia.com</a>
      </p>
    </div>
  </div>
</body>
</html>
"""
    return plain_body, html_body


def _admin_bodies(
    *, lead_id: str, lead: ValidatedLead, created_at: str
) -> tuple[str, str, str]:
    """Return (subject, plain_text, html) for the admin alert email."""
    subject = f"[Codenixia Registration {lead_id}] {lead.full_name} - {lead.interested_course}"
    plain_body = (
        f"New Student Registration - Codenixia AI Business Automation Assistant\n"
        f"======================================================================\n"
        f"Lead ID:           {lead_id}\n"
        f"Student Name:      {lead.full_name}\n"
        f"Email:             {lead.email}\n"
        f"Phone:             {lead.phone}\n"
        f"Selected Course:   {lead.interested_course}\n"
        f"Experience Level:  {lead.experience_level}\n"
        f"Privacy Consent:   Confirmed ({created_at})\n"
        f"Submitted At UTC:  {created_at}\n\n"
        f"Message:\n{lead.message}\n"
    )
    html_body = f"""\
<!DOCTYPE html>
<html>
<body style="font-family: Arial, sans-serif; background-color: #F5FAFF; padding: 24px; color: #0F172A;">
  <div style="max-width: 600px; margin: 0 auto; background: #FFFFFF; border: 1px solid #DBEAFE; border-radius: 14px; overflow: hidden;">
    <div style="background: linear-gradient(135deg, #38BDF8, #2563EB); padding: 20px 24px; color: #FFFFFF;">
      <h2 style="margin: 0; font-size: 20px;">New Student Registration</h2>
      <p style="margin: 4px 0 0; font-size: 13px; opacity: 0.95;">Lead Reference: {escape_for_html(lead_id)}</p>
    </div>
    <div style="padding: 24px;">
      <table style="width: 100%; border-collapse: collapse; font-size: 14px;">
        <tr><td style="padding: 8px 0; color: #475569; width: 155px;"><strong>Student Name</strong></td><td style="padding: 8px 0;">{escape_for_html(lead.full_name)}</td></tr>
        <tr><td style="padding: 8px 0; color: #475569;"><strong>Email</strong></td><td style="padding: 8px 0;">{escape_for_html(lead.email)}</td></tr>
        <tr><td style="padding: 8px 0; color: #475569;"><strong>Phone</strong></td><td style="padding: 8px 0;">{escape_for_html(lead.phone)}</td></tr>
        <tr><td style="padding: 8px 0; color: #475569;"><strong>Selected Course</strong></td><td style="padding: 8px 0;">{escape_for_html(lead.interested_course)}</td></tr>
        <tr><td style="padding: 8px 0; color: #475569;"><strong>Experience</strong></td><td style="padding: 8px 0;">{escape_for_html(lead.experience_level)}</td></tr>
        <tr><td style="padding: 8px 0; color: #475569;"><strong>Consent</strong></td><td style="padding: 8px 0;">Explicitly Given ({escape_for_html(created_at)})</td></tr>
      </table>
      <div style="margin-top: 16px; padding: 14px; background: #F5FAFF; border: 1px solid #DBEAFE; border-radius: 10px;">
        <div style="font-size: 12px; font-weight: bold; color: #2563EB; margin-bottom: 6px;">REGISTRATION MESSAGE</div>
        <div style="font-size: 14px; line-height: 1.5; white-space: pre-wrap;">{escape_for_html(lead.message)}</div>
      </div>
    </div>
  </div>
</body>
</html>
"""
    return subject, plain_body, html_body


def build_student_confirmation_email(
    *,
    lead_id: str,
    lead: ValidatedLead,
    created_at: str,
    sender_email: str,
) -> EmailMessage:
    """Construct the student confirmation email with subject 'Thank You for Joining Our Course!'."""
    plain_body, html_body = _student_bodies(
        lead_id=lead_id, lead=lead, created_at=created_at
    )
    msg = EmailMessage()
    msg["Subject"] = STUDENT_EMAIL_SUBJECT
    msg["From"] = sender_email if "<" in sender_email else f"Codenixia AI Academy <{sender_email}>"
    msg["To"] = lead.email
    msg.set_content(plain_body)
    msg.add_alternative(html_body, subtype="html")
    return msg


def build_lead_email_message(
    *,
    lead_id: str,
    lead: ValidatedLead,
    created_at: str,
    sender_email: str,
    recipient_email: str,
) -> EmailMessage:
    """Construct the admin notification EmailMessage with escaped student details."""
    subject, plain_body, html_body = _admin_bodies(
        lead_id=lead_id, lead=lead, created_at=created_at
    )
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender_email if "<" in sender_email else f"Codenixia Automation <{sender_email}>"
    msg["To"] = recipient_email
    msg["Reply-To"] = lead.email
    msg.set_content(plain_body)
    msg.add_alternative(html_body, subtype="html")
    return msg


def _send_http_resend(
    *,
    settings: AppSettings,
    to_email: str,
    subject: str,
    plain_body: str,
    html_body: str,
    reply_to: str | None = None,
) -> None:
    payload: dict[str, object] = {
        "from": settings.effective_sender_address,
        "to": [to_email],
        "subject": subject,
        "text": plain_body,
        "html": html_body,
    }
    if reply_to:
        payload["reply_to"] = reply_to

    resp = requests.post(
        RESEND_API_URL,
        headers={
            "Authorization": f"Bearer {settings.resend_api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=15,
    )
    if resp.status_code >= 300:
        raise RuntimeError(f"Resend HTTP {resp.status_code}: {resp.text[:200]}")


def _send_http_sendgrid(
    *,
    settings: AppSettings,
    to_email: str,
    subject: str,
    plain_body: str,
    html_body: str,
    reply_to: str | None = None,
) -> None:
    payload: dict[str, object] = {
        "personalizations": [{"to": [{"email": to_email}]}],
        "from": {"email": settings.effective_sender_address},
        "subject": subject,
        "content": [
            {"type": "text/plain", "value": plain_body},
            {"type": "text/html", "value": html_body},
        ],
    }
    if reply_to:
        payload["reply_to"] = {"email": reply_to}

    resp = requests.post(
        SENDGRID_API_URL,
        headers={
            "Authorization": f"Bearer {settings.sendgrid_api_key}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=15,
    )
    if resp.status_code >= 300:
        raise RuntimeError(f"SendGrid HTTP {resp.status_code}: {resp.text[:200]}")


def send_lead_notification(
    *,
    settings: AppSettings,
    lead_id: str,
    lead: ValidatedLead,
    created_at: str,
) -> EmailResult:
    """Send student confirmation and admin notification via the active email provider."""
    provider = settings.active_email_provider
    if provider == "none":
        return EmailResult(
            status="not_configured",
            summary=(
                "Registration saved to database. Email notifications were skipped because no "
                "email provider (Resend, SendGrid, or Gmail SMTP) is configured in .env / Secrets."
            ),
            student_status="not_configured",
            admin_status="not_configured",
            student_summary="Skipped: Transactional email provider is not configured.",
            admin_summary="Skipped: Transactional email provider / ADMIN_EMAIL is not configured.",
            provider="none",
        )

    student_plain, student_html = _student_bodies(
        lead_id=lead_id, lead=lead, created_at=created_at
    )
    admin_subject, admin_plain, admin_html = _admin_bodies(
        lead_id=lead_id, lead=lead, created_at=created_at
    )
    send_admin = settings.admin_email_configured

    student_status = "failed"
    student_summary = ""
    admin_status = "not_configured" if not send_admin else "failed"
    admin_summary = (
        "Skipped: ADMIN_EMAIL is not configured." if not send_admin else ""
    )
    errors: list[str] = []

    if provider in ("resend", "sendgrid"):
        sender_fn = _send_http_resend if provider == "resend" else _send_http_sendgrid
        try:
            sender_fn(
                settings=settings,
                to_email=lead.email,
                subject=STUDENT_EMAIL_SUBJECT,
                plain_body=student_plain,
                html_body=student_html,
            )
            student_status = "sent"
            student_summary = f"Confirmation email sent to {lead.email} via {provider.title()}."
        except Exception as exc:
            err = _sanitize_email_error(exc, settings)
            errors.append(f"Student email ({provider}): {err}")
            student_status = "failed"
            student_summary = f"Failed to send confirmation email to {lead.email} via {provider.title()}."

        if send_admin:
            try:
                sender_fn(
                    settings=settings,
                    to_email=settings.admin_email,
                    subject=admin_subject,
                    plain_body=admin_plain,
                    html_body=admin_html,
                    reply_to=lead.email,
                )
                admin_status = "sent"
                admin_summary = f"Admin alert sent to {settings.admin_email} via {provider.title()}."
            except Exception as exc:
                err = _sanitize_email_error(exc, settings)
                errors.append(f"Admin email ({provider}): {err}")
                admin_status = "failed"
                admin_summary = f"Failed to send admin alert to {settings.admin_email} via {provider.title()}."
    else:
        sender_addr = settings.effective_sender_address or settings.smtp_user
        student_msg = build_student_confirmation_email(
            lead_id=lead_id,
            lead=lead,
            created_at=created_at,
            sender_email=sender_addr,
        )
        admin_msg = (
            build_lead_email_message(
                lead_id=lead_id,
                lead=lead,
                created_at=created_at,
                sender_email=sender_addr,
                recipient_email=settings.admin_email,
            )
            if send_admin
            else None
        )
        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(settings.smtp_user, _normalize_smtp_password(settings))

                try:
                    server.send_message(student_msg)
                    student_status = "sent"
                    student_summary = f"Confirmation email sent to {lead.email}."
                except Exception as exc:
                    err = _sanitize_email_error(exc, settings)
                    errors.append(f"Student email: {err}")
                    student_status = "failed"
                    student_summary = f"Failed to send confirmation email to {lead.email}."

                if admin_msg is not None:
                    try:
                        server.send_message(admin_msg)
                        admin_status = "sent"
                        admin_summary = f"Admin alert sent to {settings.admin_email}."
                    except Exception as exc:
                        err = _sanitize_email_error(exc, settings)
                        errors.append(f"Admin email: {err}")
                        admin_status = "failed"
                        admin_summary = f"Failed to send admin notification to {settings.admin_email}."
        except Exception as exc:
            err = _sanitize_email_error(exc, settings)
            errors.append(f"SMTP connection/auth: {err}")
            student_status = "failed"
            student_summary = (
                f"Could not send confirmation email to {lead.email} due to SMTP authentication or connection failure."
            )
            if admin_msg is not None:
                admin_status = "failed"
                admin_summary = "Could not send admin notification due to SMTP failure."

    if student_status == "sent" and admin_status in ("sent", "not_configured"):
        overall_status = "sent" if admin_status == "sent" else "partial"
        overall_summary = (
            f"Confirmation email sent to {lead.email}"
            + (f" and admin alert sent to {settings.admin_email}." if admin_status == "sent" else ".")
        )
    elif student_status == "sent" or admin_status == "sent":
        overall_status = "partial"
        overall_summary = (
            "Registration saved safely. One email succeeded while another could not be delivered."
        )
    else:
        overall_status = "failed"
        overall_summary = (
            "Registration saved safely to database, but email delivery failed. "
            "Check your email provider credentials and verified sender settings."
        )

    return EmailResult(
        status=overall_status,
        summary=overall_summary,
        error_detail="; ".join(errors),
        student_status=student_status,
        admin_status=admin_status,
        student_summary=student_summary,
        admin_summary=admin_summary,
        provider=provider,
    )
