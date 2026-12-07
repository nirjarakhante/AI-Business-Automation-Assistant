"""Tests for Pandas KPI metrics, date/course/search filtering, CSV export, and Plotly charts."""

from __future__ import annotations

from datetime import date, datetime, timezone

import plotly.graph_objects as go

from src.analytics import (
    build_course_distribution_chart,
    build_daily_trend_chart,
    build_experience_breakdown_chart,
    compute_kpis,
    dataframe_to_csv_bytes,
    filter_leads_df,
    leads_to_dataframe,
)


def test_empty_analytics_returns_zero_kpis_and_valid_charts() -> None:
    df = leads_to_dataframe([])
    kpis = compute_kpis(df)
    assert kpis["total_leads"] == 0
    assert kpis["total_registrations"] == 0
    assert kpis["unique_students"] == 0
    assert kpis["todays_leads"] == 0
    assert kpis["email_success_rate"] == "0.0%"

    assert isinstance(build_course_distribution_chart(df), go.Figure)
    assert isinstance(build_daily_trend_chart(df), go.Figure)
    assert isinstance(build_experience_breakdown_chart(df), go.Figure)


def test_populated_analytics_kpis_date_course_filtering_and_csv_export() -> None:
    today_date = datetime.now(timezone.utc).date()
    today_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT10:00:00Z")
    sample_rows = [
        {
            "id": 1,
            "lead_id": "LD-20261205-000001",
            "full_name": "Neha Verma",
            "email": "neha@example.com",
            "phone": "9876543210",
            "interested_course": "Codenixia AI / LLM / Automation Internship Program",
            "experience_level": "Student / Fresher",
            "message": "Interested in internship.",
            "status": "New",
            "email_status": "sent",
            "student_email_status": "sent",
            "admin_email_status": "sent",
            "email_error": "",
            "consent_given": True,
            "consent_timestamp": today_iso,
            "created_at": today_iso,
            "updated_at": today_iso,
        },
        {
            "id": 2,
            "lead_id": "LD-20261204-000002",
            "full_name": "Vikram Mehta",
            "email": "vikram@example.com",
            "phone": "9811122233",
            "interested_course": "General Program / Partnership Inquiry",
            "experience_level": "2–5 Years (Intermediate)",
            "message": "Automation inquiry.",
            "status": "Contacted",
            "email_status": "failed",
            "student_email_status": "failed",
            "admin_email_status": "failed",
            "email_error": "SMTP error",
            "consent_given": True,
            "consent_timestamp": "2026-12-01T08:00:00Z",
            "created_at": "2026-12-01T08:00:00Z",
            "updated_at": "2026-12-01T08:00:00Z",
        },
        {
            "id": 3,
            "lead_id": "LD-20261205-000003",
            "full_name": "Neha Verma",
            "email": "neha@example.com",
            "phone": "9876543210",
            "interested_course": "General Program / Partnership Inquiry",
            "experience_level": "Student / Fresher",
            "message": "Second registration.",
            "status": "New",
            "email_status": "sent",
            "student_email_status": "sent",
            "admin_email_status": "sent",
            "email_error": "",
            "consent_given": True,
            "consent_timestamp": today_iso,
            "created_at": today_iso,
            "updated_at": today_iso,
        },
    ]

    df = leads_to_dataframe(sample_rows)
    # Latest registration first
    assert df.iloc[0]["lead_id"] == "LD-20261205-000003"

    kpis = compute_kpis(df)
    assert kpis["total_registrations"] == 3
    assert kpis["unique_students"] == 2
    assert kpis["todays_leads"] == 2
    assert kpis["sent_count"] == 2
    assert kpis["email_success_rate"] == "66.7%"

    # Course + search filtering
    filtered = filter_leads_df(
        df,
        search_text="neha",
        course_filter="Codenixia AI / LLM / Automation Internship Program",
        status_filter="New",
    )
    assert len(filtered) == 1
    assert filtered.iloc[0]["lead_id"] == "LD-20261205-000001"

    # Registration date filtering
    old_only = filter_leads_df(
        df,
        date_from=date(2026, 12, 1),
        date_to=date(2026, 12, 1),
    )
    assert len(old_only) == 1
    assert old_only.iloc[0]["lead_id"] == "LD-20261204-000002"

    today_only = filter_leads_df(df, date_from=today_date, date_to=today_date)
    assert len(today_only) == 2

    csv_bytes = dataframe_to_csv_bytes(filtered)
    csv_text = csv_bytes.decode("utf-8")
    assert "LD-20261205-000001" in csv_text
    assert "Vikram Mehta" not in csv_text

    assert isinstance(build_course_distribution_chart(df), go.Figure)
    assert isinstance(build_daily_trend_chart(df), go.Figure)
    assert isinstance(build_experience_breakdown_chart(df), go.Figure)
