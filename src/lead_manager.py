"""Lead automation workflow orchestrator.

Executes the end-to-end pipeline:
Lead Form Submission -> Input & Consent Validation -> Database Storage
-> Automatic Admin Email Notification -> Honest User Confirmation.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

from src.config import AppSettings, load_settings
from src.database import DatabaseRepository
from src.email_service import EmailResult, send_lead_notification
from src.validation import validate_lead_submission


@dataclass(frozen=True)
class LeadWorkflowResult:
    """Result returned to the UI after running the lead automation workflow."""

    success: bool
    lead_id: str | None
    errors: list[str]
    email_result: EmailResult | None
    stored_record: dict | None


def generate_lead_id() -> str:
    """Generate a unique human-readable Lead ID (e.g., LD-20261205-A1B2C3D4)."""
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    random_part = uuid.uuid4().hex[:8].upper()
    return f"LD-{date_part}-{random_part}"


def process_lead_submission(
    *,
    full_name: str,
    email: str,
    phone: str,
    interested_course: str,
    experience_level: str,
    message: str,
    consent_given: bool,
    repository: DatabaseRepository | None = None,
    settings: AppSettings | None = None,
    email_sender: Callable[..., EmailResult] = send_lead_notification,
) -> LeadWorkflowResult:
    """Validate, persist, notify admin, and return honest workflow confirmation."""
    validation = validate_lead_submission(
        full_name=full_name,
        email=email,
        phone=phone,
        interested_course=interested_course,
        experience_level=experience_level,
        message=message,
        consent_given=consent_given,
    )
    if not validation.is_valid or validation.cleaned_data is None:
        return LeadWorkflowResult(
            success=False,
            lead_id=None,
            errors=validation.errors,
            email_result=None,
            stored_record=None,
        )

    cfg = settings or load_settings()
    repo = repository or DatabaseRepository.from_settings(cfg)
    cleaned = validation.cleaned_data
    lead_id = generate_lead_id()

    # Step 1: Persist to Database FIRST so email failures NEVER cause lead loss
    stored = repo.create_lead(
        lead_id=lead_id,
        full_name=cleaned.full_name,
        email=cleaned.email,
        phone=cleaned.phone,
        interested_course=cleaned.interested_course,
        experience_level=cleaned.experience_level,
        message=cleaned.message,
        consent_given=cleaned.consent_given,
        email_status="pending",
    )

    # Step 2: Attempt Automatic Admin Email Notification
    email_result = email_sender(
        settings=cfg,
        lead_id=lead_id,
        lead=cleaned,
        created_at=stored["created_at"],
    )

    # Step 3: Record honest email delivery outcomes in DB
    repo.update_lead_email_status(
        lead_id=lead_id,
        email_status=email_result.status,
        email_error=email_result.error_detail,
        student_email_status=email_result.student_status,
        admin_email_status=email_result.admin_status,
    )
    updated_record = repo.get_lead_by_id(lead_id) or stored

    return LeadWorkflowResult(
        success=True,
        lead_id=lead_id,
        errors=[],
        email_result=email_result,
        stored_record=updated_record,
    )
